<div align="center">
  <img src="docs/media/logo.svg" alt="图核" width="68" />
  <h1>图核 Tuhe</h1>
  <p><strong>上架前，把 Excel 商品表和整批图片对一遍。</strong></p>
  <p>Offline product image QA for e-commerce · Python · Windows x64 · <a href="LICENSE">MIT</a></p>
  <a href="https://github.com/huxinchen/tuhe/actions/workflows/checks.yml"><img alt="Windows 自动化测试状态" src="https://github.com/huxinchen/tuhe/actions/workflows/checks.yml/badge.svg?branch=main" /></a>
  <p><a href="https://huxinchen.github.io/tuhe/"><strong>在线试一轮</strong></a>　·　<a href="https://github.com/huxinchen/tuhe/releases/latest"><strong>下载 Windows 版</strong></a>　·　<a href="https://huxinchen.github.io/tuhe/#video">看 34 秒演示</a>　·　<a href="README.en.md">English</a></p>
</div>

[![在 GitHub 上点 Star](docs/star.svg)](https://github.com/huxinchen/tuhe)　如果这个工具帮到了你，欢迎点击仓库右上角的 Star。下载和使用无需点赞。


**表里写红鞋，文件名也对，为什么还是配成了蓝鞋？** 下面这双鞋和标准图的外观相似度达 **0.98**。图核单独检查主色，仍然把它标为「颜色不符」。相似度只能说明外形接近。

[![图核实拍。红色标准图与蓝色来图并排，待复核列表标出颜色、型号、缺图及重复图片。](docs/media/workbench.png)](https://huxinchen.github.io/tuhe/)

## 先试试这 9 款商品

打开软件就能看到这批模拟数据。也可以直接在浏览器里 [试做 4 道看图题](https://huxinchen.github.io/tuhe/) 或 [查看本次导出的看图报告](https://huxinchen.github.io/tuhe/report.html)。

| 商品表 | 供应商来图 | 这次怎样处理 |
| --- | --- | --- |
| 红色运动鞋 | 同款蓝鞋 | 从未匹配的照片中找出红鞋，重新检查后确认 |
| iPhone 16 手机壳 | 包装写着 iPhone 15 | 标记待补换，请供应商核实机型 |
| 白色衬衫 | 缺图 | 加入补图清单 |
| 黑色背包 | 两份内容相同的文件 | 只采用一份，原图保留 |

余下 5 款逐款确认后，**7 款放行，2 款待补换**。你可以对照 [原始商品表](examples/catalog.xlsx) 和 [导出的 Excel 报告](examples/report.xlsx)，查看源表行号、图片去向、审核人和操作时间。

## 使用自己的商品

1. 完整解压 Windows 压缩包，打开 `图核/Tuhe.exe`。工作台在本机浏览器里运行，无需 Python、账号或 API 密钥。程序尚未数字签名。
2. 点击「新建核对」，选商品表和来图文件夹。确认编码、颜色、型号等列，可选填「应有图数」，也能另选一套已确认的标准图。
3. 先处理异常和存疑项。换图后重新检查，冲突仍在时填写采用依据。点击「验收与导出」保存报告和符合条件的图片副本。

**文件怎样对应？** 编码 `SH-1024` 可以匹配 `SH-1024_01.jpg` 或 `SH-1024/正面.jpg`。随机文件名请在「指定图片」列填写相对路径。支持 XLSX、XLS、XLSM、CSV、TSV。更多示例见 [使用说明](使用说明.txt)。

## 选哪个版本

| 版本 | 适合的任务 |
| --- | --- |
| [Windows 基础版 · 152 MB](https://github.com/huxinchen/tuhe/releases/download/v2.0.1/Tuhe-2.0.1-Windows-x64.zip) | 推荐先用。批量检查、OCR、标准图比对、整批看图和审核导出 |
| [Windows 增强版 · 1.74 GB](https://github.com/huxinchen/tuhe/releases/download/v2.0.1/Tuhe-2.0.1-Windows-x64-Plus.zip) | 包含基础版全部功能，另有本机 Qwen3-VL 按需描述图片细节 |

商品资料和图片在本机处理。增强版的 [AI 细看](docs/media/detail.png) 只提供线索，不会自行批准商品。发布包和文件校验值见 [Releases](https://github.com/huxinchen/tuhe/releases)。

## 从源码运行

在 Windows 上安装 Python 3.13 x64 和 Git，打开 PowerShell。首次准备模型会下载约 152 MB 的固定版本压缩包，验证 SHA-256 后仅提取四个 ONNX 文件。之后可离线运行。

~~~powershell
git clone https://github.com/huxinchen/tuhe.git
cd tuhe
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools/prepare_models.py
.venv\Scripts\python.exe app.py
~~~

已有发布包可以用 `tools/prepare_models.py --archive "压缩包路径"`。增强版请另加 `--plus`。[开发与测试](CONTRIBUTING.md) 包含打包、批量测试和复核规则说明。

图核桌面应用和网页源码采用 [MIT 许可](LICENSE)，可在保留许可声明的前提下使用、修改和分发。第三方模型及组件沿用各自许可，详见 [模型说明](MODELS.md) 和 [第三方声明](licenses/)。

<details>
<summary><strong>如何防止漏检？</strong></summary>

- 默认逐款全检。没有人工确认的款不会进入已通过目录。[整批看图](docs/media/board.png) 可以对照同一款的多张来图。
- 可选 5% 或 20% 抽检。异常和存疑款必须另审，初检正常款需等抽中样本全部通过后才可随批放行。初检正常款被退回或改选图片时，整批转全检。
- 双人模式要求初审和终审使用不同署名。本地署名无法验证真实身份。
- 导出前复查源文件，检测到变动需重新核对。只复制符合条件的图片，保留原始文件。
- 反光、多色、相似机型和无标签包装均可能导致误判。无法确认型号时请核对样品或联系供应商。任何模式都可能漏检。

</details>

<details>
<summary><strong>模型与批量测试</strong></summary>

CLIP 比较常见品类，前景主色单独估算，PP-OCRv4 读取文字，DINOv2 比较标准图。增强版另有 Qwen3-VL-2B。见 [模型及来源](MODELS.md)。

一次本机模拟测试中，1,000 个编码、5,000 张 418 × 418 PNG 的初检用时约 4 分 14 秒。9 张样图加了不同文件数据以避开缓存，其中 555 张执行了 OCR。未启用标准图库或 AI 细看，不计人工复核及导出。这个测试只验证批量流程，真实准确率和耗时请用自己的图片验证。

</details>

## 哪种错图最难查？

如果试用帮你找出了一处错图，欢迎点右上角 **Star**，方便下次上新时找到它。更想听到的是你遇到的漏检。请 [提交一个脱敏案例](https://github.com/huxinchen/tuhe/issues/new/choose)，写清商品表要求、来图差异和期望结果就够了。请勿上传真实客户表格、订单或未经授权的照片。
