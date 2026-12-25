# 开发、测试与贡献

先按 [README](README.md) 安装依赖并准备模型。Windows 10 / 11、Python 3.13 x64 是本项目的验证环境。桌面窗口依赖 tkinter，使用官方 Python 安装包时请保留 Tcl/Tk 选项。

## 用例与排查

运行以下命令前请进入项目根目录。已有 v2.0.0 发布包时，可以使用 `.venv\Scripts\python.exe tools/prepare_models.py --archive "D:\Downloads\Tuhe-2.0.0-Windows-x64.zip"` 离线提取模型。下载脚本不会运行压缩包里的程序。

~~~powershell
.venv\Scripts\python.exe -m unittest -v test_audit test_review
.venv\Scripts\python.exe app.py --table "demo/夏季上新.xlsx" --images "demo/供应商来图" --standard "demo/标准图" --policy dual
~~~

- `catalog.py` 负责列映射、商品编码和文件匹配。优先指定文件，找不到时保留缺图提示。
- `vision.py`、`reference.py`、`audit.py` 负责品类、主色、型号识别、标准图比对和选图复查。`vl.py` 的模型说明不参与放行。
- `review.py` 管理逐款全检、抽检、双人复核和记录恢复。`deliver.py` 输出报告和副本。导出前由 `app.py` 核验输入文件。
- `static/` 是桌面工作台界面。`docs/` 是独立的静态网页演示，用预设答案讲解示例，不接收文件或运行推理。
- `.venv\Scripts\python.exe tools/scale.py` 使用模拟数据跑 1,000 款、5,000 张的批量测试。请同时记录分辨率、OCR 数量和是否启用标准图，避免把流程耗时写成准确率。

## 可选的浏览器回归测试

安装 Node.js，使用 `npm install --no-save playwright-core` 和 `npx playwright-core install chromium` 准备 Chromium。在项目根目录分别运行 `node tools/check.cjs`、`node tools/policies.cjs`、`node tools/roundtrip.cjs`。默认启动项目的虚拟环境，也支持通过环境变量 `TUHE_PYTHON` 指定 Python 或 `TESTEXE` 指向打包后的 Tuhe.exe。设置 `CHECK_VL=1` 可额外检查增强版的双图说明。

## 打包

在干净的 Windows 工作副本中准备好模型和依赖，再执行以下命令。构建会更新本地交付目录。勿在 demo、models、licenses、static 或 vision-plus 中存放业务文件。

~~~powershell
.\tools\build.ps1
.venv\Scripts\python.exe tools/pack.py app
~~~

基础版运行需要四个 ONNX 文件和仓库中的类别向量。要同时构建增强版，可提前运行 `.venv\Scripts\python.exe tools/prepare_models.py --plus`。这会下载约 1.74 GB 的增强版压缩包，并从中提取模型及 Windows 运行库。`vision-plus` 不进入源代码仓库。

参考 [模型说明](MODELS.md)。如需更改 CLIP 类别向量，可另安装 requests、tokenizers，先运行 `tools/fetch.py` 下载配套权重与分词器，再维护 `tools/labels.py` 中的类别并运行它。图标已随仓库提供，重建时可安装 lucide@0.468.0 后运行 `node tools/icons.cjs`。

## 提交改进

欢迎提交可复现的误报、漏检或审核边界用例。只用合成或授权脱敏的样例。修改核对规则时，建议同时写一个会触发的正例和一个不应触发的反例。请勿提交真实商品目录、密钥、客户资料、本机审核记录或模型大文件。
