import os
import re
import requests

CHARACTER_NAME = "赛飞儿"

RAW_URL = "https://wiki.biligame.com/sr/index.php"

API_URL = "https://wiki.biligame.com/sr/api.php"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

def safe_filename(name: str) -> str:
    """
    清理 Windows 文件名非法字符
    """
    for ch in ['/', '\\', ':', '*', '?', '"', '<', '>', '|']:
        name = name.replace(ch, '_')
    return name.strip()

def get_raw_wiki_text(character_name: str) -> str:
    """
    获取 BWiki 页面源码。
    等价于访问：
    https://wiki.biligame.com/sr/index.php?title=赛飞儿/语音&action=raw
    """
    params = {
        "title": f"{character_name}/语音",
        "action": "raw"
    }

    response = requests.get(RAW_URL, params=params, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.text

def parse_template_block(block: str) -> dict:
    """
    解析一个 {{角色语音 ... }} 模板块。

    输入示例：
    |语音类型=初次见面
    |语音文件=赛飞儿-初次见面
    |语音内容=xxx

    输出：
    {
        "语音类型": "初次见面",
        "语音文件": "赛飞儿-初次见面",
        "语音内容": "xxx"
    }
    """
    data = {}
    current_key = None

    for line in block.splitlines():
        line = line.rstrip()

        if line.startswith("|") and "=" in line:
            key, value = line[1:].split("=", 1)
            current_key = key.strip()
            data[current_key] = value.strip()
        elif current_key:
            # 处理多行文本
            data[current_key] += "\n" + line.strip()

    return data

def parse_voice_items(raw_text: str) -> list[dict]:
    """
    从页面源码中提取所有 {{角色语音 ... }} 块
    """
    blocks = re.findall(r"\{\{角色语音\s*(.*?)\n\}\}", raw_text, flags=re.S)

    voices = []

    for block in blocks:
        item = parse_template_block(block)

        voice_type = item.get("语音类型")
        voice_file = item.get("语音文件")
        voice_text = item.get("语音内容")

        if not voice_type or not voice_file:
            continue

        voices.append({
            "title": voice_type,
            "file_base": voice_file,
            "text": voice_text or ""
        })

    return voices

def find_audio_url(file_base):
    """
    通过 BWiki MediaWiki API 查找音频真实下载地址。

    例如：
    file_base = 赛飞儿-初次见面

    API 会查找：
    赛飞儿-初次见面.mp3
    """
    params = {
        "action": "query",
        "list": "allimages",
        "aiprefix": file_base,
        "ailimit": 50,
        "aiprop": "url",
        "format": "json"
    }

    response = requests.get(API_URL, params=params, headers=HEADERS, timeout=30)
    response.raise_for_status()

    data = response.json()
    images = data.get("query", {}).get("allimages", [])

    if not images:
        return None

    # 优先找完全匹配的 mp3
    exact_name = f"{file_base}.mp3"

    for image in images:
        if image.get("name") == exact_name:
            return image.get("url")

    # 如果没有完全匹配，就取第一个 mp3
    for image in images:
        name = image.get("name", "")
        if name.lower().endswith(".mp3"):
            return image.get("url")

    return None

def download_file(url: str, filepath: str):
    response = requests.get(url, headers=HEADERS, timeout=60)
    response.raise_for_status()

    with open(filepath, "wb") as f:
        f.write(response.content)

    return len(response.content)

def main():
    save_dir = os.path.join("voices", CHARACTER_NAME)
    os.makedirs(save_dir, exist_ok=True)

    print(f"正在读取 BWiki 页面：{CHARACTER_NAME}/语音")

    raw_text = get_raw_wiki_text(CHARACTER_NAME)
    voices = parse_voice_items(raw_text)

    print(f"解析到语音条目数量：{len(voices)}")

    if not voices:
        print("没有解析到语音条目。")
        return

    success_count = 0
    fail_count = 0

    for index, item in enumerate(voices, start=1):
        title = item["title"]
        file_base = item["file_base"]
        text = item["text"]

        print(f"\n[{index}/{len(voices)}] {title}")
        print(f"语音文件名基础名：{file_base}")
        print(f"文本：{text[:50]}...")

        audio_url = find_audio_url(file_base)

        if not audio_url:
            print(f"未找到音频文件：{file_base}.mp3")
            fail_count += 1
            continue

        filename = safe_filename(f"{index:03d}_{title}.mp3")
        filepath = os.path.join(save_dir, filename)

        try:
            size = download_file(audio_url, filepath)
            print(f"已下载：{filepath}")
            print(f"大小：{size} 字节")
            success_count += 1
        except Exception as e:
            print(f"下载失败：{e}")
            fail_count += 1

    print("\n下载完成")
    print(f"成功：{success_count}")
    print(f"失败：{fail_count}")
    print(f"保存目录：{save_dir}")

if __name__ == "__main__":
    main()