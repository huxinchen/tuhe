# 本机模型与检查范围 · Local models

| 项目 | 使用方式 | 容易出错的场景 |
| --- | --- | --- |
| [CLIP ViT-B/32](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6b7c523703ae26e39be4b03774966f8571c7f523/onnx) | 将商品图片与内置常用品类比较 | 商品名不在词表，或画面包含多个品类 |
| 前景主色统计 | 与表格颜色及可用的标准图颜色分别比较 | 多色、透明、复杂背景和强烈反光 |
| [PP-OCRv4](https://github.com/PaddlePaddle/PaddleOCR) | 从包装提取可见型号文字。检测、识别模型来自 [RapidOCR 1.4.4](https://pypi.org/project/rapidocr-onnxruntime/1.4.4/) | 无标签、斜拍、文字太小或同时列出多个型号 |
| [DINOv2 Small](https://huggingface.co/Xenova/dinov2-small/tree/c2bb04a51fab207c420665f1946016107bffc701/onnx) | 对照同一编码下的标准图，并推荐相似的未匹配图片 | 同款异色、角度变化、相近型号 |
| [Qwen3-VL-2B Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/tree/52d6c8ffea26cc873ac5ad116f8631268d7eb503) | 增强版使用 [llama.cpp](https://github.com/ggml-org/llama.cpp) 按需描述来图或与标准图对照。模型为 Q4_K_M，视觉投影器为 Q8_0 | 可能误读文字、遗漏细节或补出图中不存在的信息 |

DINOv2 分值是特征向量的余弦相似度。它不等于同款概率、置信度或软件准确率。相同文件只采用一份，近似重图需人工核对。模型许可与第三方声明随发布包提供，见 `licenses` 和增强版中的 `vision-plus` 目录。

All inference runs on the local machine. Visual similarity is a cosine score, not a probability. Text must be visible to verify model numbers. Qwen3-VL is optional and never makes approval decisions. Third-party licenses are included in the Windows archives.
