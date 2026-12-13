# 导出《三国志》裴注版

来源为 Ancient-China-Books/sanguozhi 的电子书源文件。脚本读取 ZIP 中的 NCX 目录和 65 卷 XHTML，按原段落顺序保存正文与标记为 style7 的裴注片段，使用 OpenCC 转为简体。电子书附录不在导出范围内。

在仓库根目录运行下列 PowerShell 命令。

```powershell
$zip = Join-Path $env:TEMP 'sanguozhi-source-master.zip'
Invoke-WebRequest 'https://codeload.github.com/Ancient-China-Books/sanguozhi/zip/refs/heads/master' -OutFile $zip
uv run --no-project --with beautifulsoup4 --with lxml --with opencc-python-reimplemented python scripts/export_sanguozhi.py $zip data/raw/sanguozhi-pei-zh-hans.json
```

输出的 contents 是卷目录。chapters 保存每卷的来源链接与段落。段落包含原始锚点及按阅读顺序排列的 segments，类型为 main_text 或 pei_annotation。

整本导出文件可直接批量入库。在 backend 目录运行：

```powershell
uv run --no-sync python -m app.import_corpus ../data/raw/sanguozhi-pei-zh-hans.json
```

每卷创建一个快照，正文和注文按原顺序转换为独立的入库记录。原始段落锚点留在导出 JSON。重复导入相同文件会跳过已有快照，旧样本仍可查阅。自动繁简转换后的文本尚需校勘。
