import os, pathlib, sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
os.chdir(HERE)  # 书中示例按相对路径读取契约文件
