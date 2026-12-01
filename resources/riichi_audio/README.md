# 立直声明音效

`riichi_declare.wav` 由立直录音剪辑而成，格式为 48 kHz 双声道 PCM16 WAV。声音在 2.5 秒的声明动画内约 0.46 秒处起音，保留尾音。规格和 SHA-256 见 [素材清单](sources.json)。

每次立直进入播放队列后只触发一次音效。立直音效使用独立的单次播放通道，背景音乐可同时继续播放。

`QT_QPA_PLATFORM=offscreen` 或 `minimal` 的验收环境默认静音，仍记录声明序号并去重。测试可显式指定 `enabled`。离线工具可使用 `prepare_riichi_sound()` 生成指定音量的 PCM 文件。
