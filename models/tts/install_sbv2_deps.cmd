@echo off
chcp 65001 >nul
echo [NekoStage] 正在为 Style-Bert-VITS2 安装推理依赖与日/中分词器...
"D:\ag\outbox\galchat\.venv\Scripts\pythonw.exe" -m pip install -U style-bert-vits2 pyopenjtalk
echo.
echo 安装完成！请将 SBV2 模型文件夹放入当前目录的 sbv2 子文件夹中。
pause
