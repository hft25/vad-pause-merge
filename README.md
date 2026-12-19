# VAD Pause Merge · 将逐帧语音标记合并成带确认时间的片段

连续说话中短暂停顿可能把一句话切成多段。我写了一个 Python 工具，用连续静音长度决定是否切段，同时保留最后一个语音帧的结束时刻和系统能够确认停顿的时刻。

## 快速运行

Python 3.10+，仅使用标准库。示例无需麦克风、模型或原生库。

```sh
python -B segments.py frames.txt --hop 160 --silence-ms 30
python -B -m unittest -v
```

[示例](frames.txt) 有 10 帧。若每次出现静音都切段，会得到 3 段。用 30 ms 门槛合并 20 ms 的短停顿，保留恰好 30 ms 的停顿，得到以下两段。

| 起始 ms | 语音结束 ms | 确认 ms | 原因 |
| ---: | ---: | ---: | --- |
| 0 | 50 | 80 | silence |
| 80 | 90 | null | eof |

## ✨ 改进点 (My Contributions)

- 以整数毫秒处理 16 kHz 下 160 或 256 个采样点的帧，分别对应 10 和 16 ms。只合并短于门槛的静音。
- 分开输出 `end_ms` 和 `confirmed_ms`。16 ms 帧配 100 ms 门槛时要等 7 帧，即 112 ms，语音边界保持在最后一个语音帧的右端。
- 区分未知帧和文件结束。两者都能结束当前片段，都不伪造静音确认时间。

## 输入与输出

接受从 0 连续编号的 UTF-8 文本，每行如 `[0] 0.900000, 1`。最后一列为语音 1、静音 0 或未知 -1。未知帧对应负概率值，普通帧概率须在 0 到 1 之间。沿用原标记，避免从舍入后的概率反推标签。`--hop` 必填，`--silence-ms` 为正整数，默认 100。

输出 JSON 数组，片段覆盖左闭右开区间，包含合并的内部停顿，排除尾部静音。`reason` 取 silence、unknown 或 eof。纯静音输出空数组。正常退出 0，文件错误、空日志、漏帧、重复编号及错误参数退出 2。

[merge](segments.py) 可迭代处理，状态空间为常数。CLI 收集全部片段后统一输出，避免解析失败时留下部分结果。单靠帧标记无法衡量语义分句准确率。

## 验证与来源

[8 项测试](test_segments.py) 包括 8,176 组二值帧序列与参数组合，用按语音帧索引分组的独立算法校验起止、确认时间和结束原因。

输入格式参考 [TEN VAD 的示例输出](https://github.com/TEN-framework/ten-vad/blob/d3bf5b1719f89e81c91d42c9bdc6b23fa5cf6a76/examples/test.py)。上游 Copyright © 2025 Agora，适用[含附加条件的上游许可](https://github.com/TEN-framework/ten-vad/blob/d3bf5b1719f89e81c91d42c9bdc6b23fa5cf6a76/LICENSE)。本仓库只包含独立编写的后处理工具、测试和合成帧数据，未分发模型、音频或原生库。原创内容采用 [MIT 许可](LICENSE)。
