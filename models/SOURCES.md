# 随包提供的本地模型

两个 ONNX 权重保持上游文件内容，仅在本包内重命名。推理使用 OpenCV DNN。程序按 SHA-256 检查文件，不会联网补齐或替换。请保留本目录的来源及许可证文件。

## RTMPose-m

- 用于单人身体关键点，COCO 17 点，输入 192 × 256，复盘取肩、肘、腕、髋、膝与踝。
- 来源为 [Tau-J / RTMPose 发布的 ONNX SDK 压缩包](https://huggingface.co/Tau-J/RTMPose/blob/main/rtmposev1/onnx_sdk/rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504.zip)，项目见 [OpenMMLab MMPose](https://github.com/open-mmlab/mmpose)。版权信息见 [Apache 2.0 许可文件](LICENSE-RTMPose.txt)。
- 原压缩包 SHA-256 为 `f7fbb6c5c11a1bb70f3d445e4ddec5d144ea89ad5649c081ef976f9b24a0b741`。
- 原文件 end2end.onnx 在本包为 `rtmpose-m.onnx`，SHA-256 为 `5c0a4bf67953e6d2ac43ce15e77dc9d5d354ae18430a47d2c5963a7bc5683e3c`。

## YOLOX-Nano

- 用于找到球员位置。小球追踪另用颜色、运动、轨迹连续性与球场约束。
- 来源为 [Megvii-BaseDetection / YOLOX](https://github.com/Megvii-BaseDetection/YOLOX)，下载自 [0.1.1rc0 官方发布](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx)。保留项目 [Apache 2.0 许可文件](LICENSE-YOLOX.txt)。
- 原文件 yolox_nano.onnx 在本包为 `yolox-nano.onnx`，SHA-256 为 `c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d`。

