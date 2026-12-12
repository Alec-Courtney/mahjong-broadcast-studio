"""Verify audio duration, cue placement, headroom and silent/error transport."""
from array import array
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import tempfile
import subprocess
import unittest
from unittest.mock import patch, Mock
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
import postmatch_audio as audio


class FakeMusicLoop:
    def __init__(self):
        self.active = False
        self.paused = False
        self.calls = []

    def play(self, path):
        self.calls.append(('play', path));self.active = True;self.paused = False

    def pause(self):
        if self.active:self.calls.append(('pause',));self.paused = True

    def resume(self):
        if self.active:self.calls.append(('resume',));self.paused = False

    def close(self):
        self.calls.append(('close',));self.active = False;self.paused = False


class PostMatchAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(dir=ROOT/'tests')
        folder = Path(cls.directory.name)
        tone = array('h', (round(12000 * math.sin(math.tau * index / 120)) for index in range(120)))
        stereo_tone = array('h', (sample for sample in tone for _ in range(audio.CHANNELS)))
        cls.music = audio._write_pcm(folder/'test-music.wav', stereo_tone * 1600)
        cls.track = audio.mix_soundtrack(folder/'all.wav', music_path=cls.music, music_volume=1., sfx_volume=1.)
        with wave.open(str(cls.track), 'rb') as stream:
            cls.parameters = stream.getparams()
            cls.samples = array('h')
            cls.samples.frombytes(stream.readframes(stream.getnframes()))

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_bundled_effects_match_manifest_and_survive_mono_downmix(self):
        manifest = json.loads((audio.ASSET_DIR/'sources.json').read_text(encoding='utf-8'))
        self.assertEqual(set(manifest), {cue.name for cue in audio.sound_cues()})
        for cue in audio.sound_cues():
            with self.subTest(cue=cue.name):
                entry = manifest[cue.name]
                path = audio.ASSET_DIR/(cue.name+'.wav')
                self.assertEqual(sha256(path.read_bytes()).hexdigest(), entry['packaged_sha256'])
                self.assertEqual(entry['runtime_gain_db'], cue.gain_db)
                samples = audio._pcm(path)
                self.assertEqual(len(samples), entry['sample_frames'] * audio.CHANNELS)
                self.assertEqual(entry['sample_frames'] / audio.SAMPLE_RATE, entry['duration_seconds'])
                self.assertEqual(list(samples[:2] + samples[-2:]), [0, 0, 0, 0])
                peak = max(map(abs, samples)) / 32768
                self.assertEqual(peak, entry['peak'])
                self.assertLessEqual(peak, audio.EFFECT_PEAK_LIMIT)
                # Keep more energy in the mono sum than in the stereo difference.
                self.assertGreater(sum(left * right for left, right in zip(samples[::2], samples[1::2])), 0)

    def test_complete_holds_have_the_requested_length_and_extra_fade(self):
        self.assertEqual(self.parameters[:3], (2, 2, 48000))
        self.assertAlmostEqual(self.parameters.nframes/self.parameters.framerate, 39.467, places=5)
        self.assertAlmostEqual(audio.soundtrack_duration(23., 7.), 39.467, places=5)

    def test_exit_effects_move_with_chart_hold_without_moving_entry_effects(self):
        normal, longer = audio.sound_cues(15), audio.sound_cues(27)
        self.assertEqual(normal[:3], longer[:3])
        for a, b in zip(normal[3:], longer[3:]):
            self.assertAlmostEqual(b.time-a.time, 12.)
        self.assertAlmostEqual(normal[3].time, 21.087)
        self.assertAlmostEqual(normal[4].time, 23.187)

    def test_full_volume_mix_has_headroom_and_clean_endpoints(self):
        self.assertGreater(max(abs(n) for n in self.samples), 1000)
        self.assertLessEqual(max(abs(n) for n in self.samples), 31129)
        self.assertEqual(list(self.samples[:2]), [0, 0])
        self.assertEqual(list(self.samples[-2:]), [0, 0])

    def test_music_continues_during_both_holds_and_across_the_page_change(self):
        for start in (8., 15., 20.8, 21.2, 27., 36.):
            first = round(start*48000)*2
            window = self.samples[first:first+4800*2]
            with self.subTest(time=start):
                self.assertGreater(sum(value*value for value in window)/len(window), 100.)

    def test_unset_music_leaves_hold_silent_and_keeps_data_sweep_at_new_time(self):
        player = audio.PostMatchAudio(cache_dir=Path(self.directory.name)/'default')
        target = player.prepare(chart_hold=2., stats_hold=0.)
        self.assertIsInstance(target, Path, player.error)
        self.assertIsNone(player.music_path)
        with wave.open(str(target), 'rb') as stream:
            samples = array('h')
            samples.frombytes(stream.readframes(stream.getnframes()))
        # Entry effects end at 5.517s; graph remains complete until 7.967s.
        first, last = round(6*48000)*2, round(7*48000)*2
        self.assertTrue(all(value == 0 for value in samples[first:last]))
        cue = audio.sound_cues(2.)[-1].time
        first, last = round((cue+.1)*48000)*2, round((cue+.4)*48000)*2
        self.assertGreater(max(abs(value) for value in samples[first:last]), 100)

    def test_graph_sound_is_audible_at_selected_level_and_occurs_once(self):
        target = audio.mix_soundtrack(Path(self.directory.name)/'graph-level.wav',
                                     music_enabled=False, sfx_volume=.7)
        with wave.open(str(target), 'rb') as stream:
            mixed = array('h');mixed.frombytes(stream.readframes(stream.getnframes()))
        with wave.open(str(audio.ASSET_DIR/'graph_reveal.wav'), 'rb') as stream:
            original = array('h');original.frombytes(stream.readframes(stream.getnframes()))
        first = round(2.*48000)*2
        actual = mixed[first:first+len(original)]
        # No other cue overlaps the 2.0–4.667s graph event. Keep the operator's
        # selected 70% level instead of burying it behind another -10dB cut.
        energy_ratio = (sum(value*value for value in actual)/sum(value*value for value in original))**.5
        self.assertAlmostEqual(energy_ratio, .7, places=3)
        for left, right in ((6.,20.9),(25.,38.9)):
            self.assertTrue(all(value == 0 for value in mixed[round(left*48000)*2:round(right*48000)*2]))

    def test_playback_uses_only_the_same_installed_cues_on_every_machine(self):
        folder = Path(self.directory.name) / 'local-cues'
        graph = folder / 'postmatch_audio' / 'graph_reveal.wav'
        layout = folder / 'postmatch_audio' / 'layout_sweep.wav'
        player = audio.PostMatchAudio(cache_dir=folder / 'cache')
        options = dict(chart_hold=0., stats_hold=0., music_enabled=False, sfx_volume=1.)
        with patch.object(audio, 'ROOT', folder):
            bundled = player.prepare(**options)
            self.assertIsInstance(bundled, Path, player.error)
            stereo = array('h', [8192, -8192, -8192, 8192])
            audio._write_pcm(graph, stereo * (round(2.667 * audio.SAMPLE_RATE) // 2))
            graph_only = player.prepare(**options)
            self.assertIsInstance(graph_only, Path, player.error)
            self.assertEqual(graph_only, bundled)
            audio._write_pcm(layout, stereo * (round(1.6 * audio.SAMPLE_RATE) // 2))
            recovered = player.prepare(**options)
            self.assertIsInstance(recovered, Path, player.error)
            self.assertEqual(recovered, graph_only)
            layout.write_bytes(b'invalid recording')
            self.assertEqual(player.prepare(**options), graph_only)
            graph.write_bytes(b'invalid recording')
            self.assertEqual(player.prepare(**options), bundled)
            self.assertEqual(player.error, '')

    def test_standard_wav_music_needs_no_ffmpeg_and_mixes_without_sfx(self):
        target = Path(self.directory.name)/'custom.wav'
        with patch.object(audio.shutil, 'which', return_value=None):
            audio.mix_soundtrack(target, chart_hold=0., stats_hold=0., music_path=self.track, sfx_enabled=False)
        self.assertTrue(target.is_file())

    def test_common_audio_formats_decode_without_a_system_ffmpeg(self):
        converter=audio.audio_converter()
        self.assertTrue(converter)
        for suffix in ('mp3','flac','ogg','m4a','aac','wav'):
            path=Path(self.directory.name)/('compatibility.'+suffix)
            with self.subTest(format=suffix):
                subprocess.run([converter,'-y','-v','error','-i',str(self.music),'-t','0.15','-ar','44100','-ac','1',str(path)],
                    check=True,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                with patch.object(audio.shutil,'which',return_value=None):
                    samples=audio._decode_music(path,.2)
                self.assertGreater(len(samples),1000)
                self.assertGreater(max(map(abs,samples)),100)

    def test_muted_prepare_and_transport_do_not_touch_a_sound_device(self):
        player = audio.PostMatchAudio()
        with patch.object(player, '_command', side_effect=AssertionError('Device touched')):
            self.assertIsNone(player.prepare(music_enabled=False, sfx_enabled=False))
            self.assertEqual(player.error, '')
            self.assertTrue(player.play())
            self.assertTrue(player.pause())
            self.assertTrue(player.seek(10.))
            self.assertTrue(player.resume())
            self.assertTrue(player.stop())
            player.close()

    def test_missing_music_reports_a_preparation_error(self):
        player = audio.PostMatchAudio()
        self.assertIsNone(player.prepare(music_path=Path(self.directory.name)/'missing.mp3', sfx_enabled=False))
        self.assertIn('声音准备失败', player.error)

    def test_preparation_is_safe_for_a_background_worker(self):
        player = audio.PostMatchAudio(cache_dir=Path(self.directory.name)/'cache')
        with patch.object(player, '_command', side_effect=AssertionError('Device touched')):
            result = player.prepare(chart_hold=0., stats_hold=0., music_path=self.track, sfx_enabled=False)
        self.assertIsInstance(result, Path)
        self.assertEqual(player.error, '')

    def test_pause_seek_and_resume_use_one_continuous_track(self):
        player = audio.PostMatchAudio()
        player.path = self.track
        player.duration = 39.467
        commands = []
        def command(value):
            commands.append(value)
            return '1200' if value.startswith('status ') else ''
        with patch.object(player, '_command', side_effect=command):
            self.assertTrue(player.play())
            self.assertTrue(player.pause())
            self.assertTrue(player.seek(23.967))
            self.assertTrue(player.resume())
            self.assertTrue(player.stop())
            player.close()
        self.assertEqual(sum(value.startswith('open ') for value in commands), 1)
        self.assertTrue(any(value.endswith('from 23967') for value in commands))

    def test_legacy_filename_rejection_uses_one_shot_pcm_and_keeps_transport_controls(self):
        player=audio.PostMatchAudio()
        player.path=self.track;player.duration=39.467
        native=Mock();native.position.return_value=1.2
        player._effects=native
        with patch.object(player,'_command',side_effect=RuntimeError('invalid long filename')):
            self.assertTrue(player.play(),player.error)
            native.play.assert_called_once_with(self.track,loop=False,position=0.)
            self.assertTrue(player.pause());native.pause.assert_called_once()
            self.assertTrue(player.resume())
            native.play.assert_called_with(self.track,loop=False,position=1.2)
            self.assertTrue(player.seek(2.5))
            native.play.assert_called_with(self.track,loop=False,position=2.5)
            self.assertTrue(player.stop());native.close.assert_called()

    def test_selected_music_has_a_separate_loop_and_effects_file_is_silent_during_holds(self):
        player = audio.PostMatchAudio(cache_dir=Path(self.directory.name)/'independent')
        self.assertIsInstance(player.prepare(music_path=self.music), Path, player.error)
        self.assertNotEqual(player.path, player.music_path)
        with wave.open(str(player.music_path), 'rb') as stream:
            self.assertAlmostEqual(stream.getnframes()/stream.getframerate(), 3.6, places=4)
        with wave.open(str(player.path), 'rb') as stream:
            samples = array('h');samples.frombytes(stream.readframes(stream.getnframes()))
        for left, right in ((6.,20.9),(25.,38.9)):
            self.assertTrue(all(value == 0 for value in samples[round(left*48000)*2:round(right*48000)*2]))

    def test_full_volume_independent_tracks_keep_combined_peak_headroom(self):
        player = audio.PostMatchAudio(cache_dir=Path(self.directory.name)/'headroom')
        self.assertIsInstance(player.prepare(music_path=self.music, music_volume=1., sfx_volume=1.), Path, player.error)
        peaks = []
        for path in (player.music_path, player.path):
            with wave.open(str(path), 'rb') as stream:
                samples = array('h');samples.frombytes(stream.readframes(stream.getnframes()))
            peaks.append(max(abs(value) for value in samples)/32768.)
        self.assertGreater(peaks[0], .1)
        self.assertGreater(peaks[1], .1)
        self.assertLessEqual(sum(peaks), .95)

    def test_next_page_and_natural_completion_do_not_repeat_or_restart_music(self):
        player = audio.PostMatchAudio(cache_dir=Path(self.directory.name)/'reuse')
        player._music = FakeMusicLoop()
        self.assertIsInstance(player.prepare(chart_hold=0., stats_hold=0., music_path=self.music), Path, player.error)
        commands = []
        def command(value):
            commands.append(value)
            return '500' if value.startswith('status ') else ''
        with patch.object(player, '_command', side_effect=command):
            self.assertTrue(player.play())
            music_path = player.music_path
            self.assertTrue(player.seek(5.967))
            self.assertEqual(sum(call[0]=='play' for call in player._music.calls), 1)
            self.assertTrue(player.finish_effects())
            self.assertTrue(player.music_active)
            effect_play_count = sum(value.startswith('play ') for value in commands)
            self.assertTrue(player.pause());self.assertTrue(player.music_paused)
            self.assertTrue(player.resume());self.assertFalse(player.music_paused)
            self.assertEqual(sum(value.startswith('play ') for value in commands), effect_play_count)
            # A repeat with different page holds reuses the same live music.
            self.assertIsInstance(player.prepare(chart_hold=2., stats_hold=3., music_path=self.music), Path, player.error)
            self.assertEqual(player.music_path, music_path)
            self.assertTrue(player.play())
            self.assertEqual(sum(call[0]=='play' for call in player._music.calls), 1)
            self.assertTrue(player.set_music_enabled(False))
            self.assertFalse(player.music_active)
            player.close()


if __name__ == '__main__':
    unittest.main()
