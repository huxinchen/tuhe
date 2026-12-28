# Tuhe · Offline product image QA

[![Star on GitHub](docs/star.svg)](https://github.com/huxinchen/tuhe)　If this tool helped, you can star it at the top right of the repository. Downloads are always available.


[![Windows tests](https://github.com/huxinchen/tuhe/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/huxinchen/tuhe/actions/workflows/checks.yml)

[Try the English demo](https://huxinchen.github.io/tuhe/en.html) · [中文](README.md) · [Download for Windows](https://github.com/huxinchen/tuhe/releases/latest) · [34-second demo](https://huxinchen.github.io/tuhe/#video) · [Sample report](https://huxinchen.github.io/tuhe/report.html)

A supplier sent the right SKU with the wrong photo. The catalog says **red**, but the shoe is **blue**. The reference and the new photo score **0.98** on visual similarity. Tuhe checks color separately and flags the mismatch.

[![A red reference shoe beside a blue supplier photo, with the color mismatch flagged](docs/media/workbench.png)](https://huxinchen.github.io/tuhe/)

Tuhe runs locally on Windows x64. It pairs supplier images with an Excel or CSV catalog and helps reviewers catch missing images, duplicate files, color conflicts, and model text that disagrees with the listing. **The current desktop interface is in Chinese.**

## Try the included batch

1. Download a ZIP from [Releases](https://github.com/huxinchen/tuhe/releases/latest). Start with the 152 MB base build. The 1.74 GB Plus build adds on-demand local image descriptions using Qwen3-VL. The binaries are unsigned.
2. Extract the full archive, run `Tuhe.exe` and wait for the local browser window. No API keys or Python setup are needed.
3. Review the nine sample products. Replace the blue shoe with the unassigned red photo, return the mismatched case and the missing shirt for a reshoot, and keep one copy of the backpack. Approve the five remaining products after reviewing them.
4. Export seven approved image copies and two requests for replacement. Compare the [input](examples/catalog.xlsx) with the [output workbook](examples/report.xlsx).

## Check your own files

Select **新建核对** (new batch), choose the catalog and incoming image folder, and check the column mapping. SKU `SH-1024` matches `SH-1024_01.jpg` or `SH-1024/front.jpg`. Use explicit relative filenames for random camera names. A separate folder of approved references is optional.

The default mode requires human confirmation for every product. Optional modes sample 5% or 20% of unflagged products, or require two distinct reviewer names. Rejecting or replacing an initially unflagged item escalates a sampled batch to full review. Names are self-reported. Source changes invalidate the batch at export. Original photos stay untouched.

Model text must be legible. The software cannot establish compatibility, authenticity or physical dimensions from appearance alone. Use a labeled batch of your own to evaluate results. [Model sources](MODELS.md)

## Run from source

Windows x64, Python 3.13 and PowerShell are the tested setup.

~~~powershell
git clone https://github.com/huxinchen/tuhe.git
cd tuhe
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools/prepare_models.py
.venv\Scripts\python.exe -m unittest -v test_audit test_review
.venv\Scripts\python.exe app.py
~~~

The preparation script downloads the pinned Windows archive, verifies its SHA-256 digest, and extracts only the four ONNX weights. An existing release ZIP can be passed with `--archive`. Use `--plus` for the optional Windows llama.cpp runtime and Qwen3-VL weights. No runtime download is required.

The original application and demo code are available under the [MIT License](LICENSE). Third-party models and libraries retain their [respective terms](licenses/). If Tuhe caught a mismatch, a **Star** helps you find it again. Please [report a missed case](https://github.com/huxinchen/tuhe/issues/new/choose) using synthetic examples only.
