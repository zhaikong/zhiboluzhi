# LangBoCat 授权码生成器

## 运行方法

### 方式一：双击启动（推荐）

1. 双击 `start_license_gui.command` 文件
2. 首次运行会自动创建虚拟环境并安装依赖
3. 等待安装完成后，授权码生成器界面会自动打开

### 方式二：命令行运行

```bash
cd /Users/jishudashen/Desktop/直播监控/LangBoCat
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 tools/license_gui.py
```

## 使用步骤

1. **生成密钥对**（首次使用）
   - 点击"选择目录"按钮，选择密钥保存位置
   - 点击"生成密钥对"按钮，生成公钥和私钥

2. **生成激活码**
   - 点击"选择私钥"按钮，加载生成的私钥文件（`license_private.pem`）
   - 输入设备码（从需要激活的设备获取）
   - 设置授权天数（如：365）
   - 点击"生成"按钮

3. **复制或保存**
   - 点击"复制激活码"按钮，复制激活码
   - 或点击"保存授权文件"保存为 `.lbc` 文件

## 文件说明

| 文件 | 说明 |
|------|------|
| `start_license_gui.command` | macOS 启动脚本 |
| `requirements.txt` | Python 依赖 |
| `tools/license_gui.py` | 授权码生成器主程序 |

## 依赖

- Python 3.10+
- flet
- cryptography

## 注意事项

- 私钥文件（`license_private.pem`）请妥善保管，不要泄露
- 公钥文件（`license_public.pem`）用于验证激活码
