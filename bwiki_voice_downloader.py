import os
import re
import time
import argparse
import requests

# =========================
# 默认配置
# =========================

DEFAULT_CHARACTER_NAMES = ["赛飞儿"]

# 可选语种：
# zh = 中文
# ja = 日文
# en = 英文
# ko = 韩文
DEFAULT_LANGUAGE = "zh"

RAW_URL = "https://wiki.biligame.com/sr/index.php"
API_URL = "https://wiki.biligame.com/sr/api.php"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

# 是否显示更详细的调试信息
DEBUG = False

def http_get(url, **kwargs):
    """
    统一的 GET 请求函数。
    trust_env=False 表示不读取系统代理环境变量。
    可以避免 requests 自动走错误代理。
    """
    session = requests.Session()
    session.trust_env = False
    return session.get(url, **kwargs)

# =========================
# 语种配置
# =========================

LANGUAGE_CONFIG = {
    "zh": {
        "display": "中文",
        "text_key": "语音内容",
        "keywords": ["中文", "中配", "国语", "普通话", "Chinese", "CN", "zh", "中"],
        "filename_suffixes": [
            "",
            "-中文",
            "_中文",
            "中文",
            "-中",
            "_中",
            "中",
            "-中配",
            "_中配",
            "中配",
            "-国语",
            "_国语",
            "国语",
            "-CN",
            "_CN",
            "CN",
            "-Chinese",
            "_Chinese",
            "Chinese",
        ],
    },
    "ja": {
        "display": "日文",
        "text_key": "语音内容日语",
        "keywords": ["日语", "日文", "日配", "Japanese", "JP", "ja"],
        "filename_suffixes": [
            "-日语",
            "_日语",
            "日语",
            "-日文",
            "_日文",
            "日文",
            "-日配",
            "_日配",
            "日配",
            "-JP",
            "_JP",
            "JP",
            "-Japanese",
            "_Japanese",
            "Japanese",
        ],
    },
    "en": {
        "display": "英文",
        "text_key": "语音内容英语",
        "keywords": ["英语", "英文", "英配", "English", "EN", "en"],
        "filename_suffixes": [
            "-英语",
            "_英语",
            "英语",
            "-英文",
            "_英文",
            "英文",
            "-英配",
            "_英配",
            "英配",
            "-EN",
            "_EN",
            "EN",
            "-English",
            "_English",
            "English",
        ],
    },
    "ko": {
        "display": "韩文",
        "text_key": "语音内容韩语",
        "keywords": ["韩语", "韩文", "韩配", "Korean", "KR", "KO", "ko"],
        "filename_suffixes": [
            "-韩语",
            "_韩语",
            "韩语",
            "-韩文",
            "_韩文",
            "韩文",
            "-韩配",
            "_韩配",
            "韩配",
            "-KR",
            "_KR",
            "KR",
            "-KO",
            "_KO",
            "KO",
            "-Korean",
            "_Korean",
            "Korean",
        ],
    },
}

def safe_filename(name: str) -> str:
    """
    清理 Windows 文件名非法字符
    """
    for ch in ['/', '\\', ':', '*', '?', '"', '<', '>', '|']:
        name = name.replace(ch, '_')
    return name.strip()

def normalize_language(language: str) -> str:
    """
    将用户输入的语种转换为 zh / ja / en / ko
    """
    language = language.strip().lower()

    mapping = {
        "zh": "zh",
        "cn": "zh",
        "chinese": "zh",
        "中文": "zh",
        "中": "zh",
        "汉语": "zh",
        "国语": "zh",
        "普通话": "zh",
        "中配": "zh",

        "ja": "ja",
        "jp": "ja",
        "japanese": "ja",
        "日文": "ja",
        "日语": "ja",
        "日": "ja",
        "日配": "ja",

        "en": "en",
        "english": "en",
        "英文": "en",
        "英语": "en",
        "英": "en",
        "英配": "en",

        "ko": "ko",
        "kr": "ko",
        "korean": "ko",
        "韩文": "ko",
        "韩语": "ko",
        "韩": "ko",
        "韩配": "ko",
    }

    return mapping.get(language, language)

def get_raw_wiki_text(character_name: str) -> str:
    """
    获取 BWiki 页面源码。
    等价于访问：
    https://wiki.biligame.com/sr/index.php?title=角色名/语音&action=raw
    """
    params = {
        "title": f"{character_name}/语音",
        "action": "raw"
    }

    response = http_get(RAW_URL, params=params, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.text

def parse_template_block(block: str) -> dict:
    """
    解析一个 {{角色语音 ... }} 模板块。

    支持字段示例：

    |语音类型=初次见面
    |语音文件=赛飞儿-初次见面
    |语音内容=中文文本
    |语音内容日语=日文文本
    |语音内容英语=英文文本
    |语音内容韩语=韩文文本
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
            data[current_key] += "\n" + line.strip()

    return data

def parse_voice_items(raw_text: str, language: str) -> list[dict]:
    """
    从页面源码中提取所有 {{角色语音 ... }} 块，并根据语种选择对应文本字段
    """
    blocks = re.findall(r"\{\{角色语音\s*(.*?)\n\}\}", raw_text, flags=re.S)

    voices = []

    lang_config = LANGUAGE_CONFIG[language]
    text_key = lang_config["text_key"]

    for block in blocks:
        item = parse_template_block(block)

        voice_type = item.get("语音类型")
        voice_file = item.get("语音文件")

        # 根据语种取文本
        # 中文：语音内容
        # 日文：语音内容日语
        # 英文：语音内容英语
        # 韩文：语音内容韩语
        voice_text = item.get(text_key)

        # 如果指定语种没有文本，则退回中文文本
        if not voice_text:
            voice_text = item.get("语音内容", "")

        if not voice_type or not voice_file:
            continue

        voices.append({
            "title": voice_type,
            "file_base": voice_file,
            "text": voice_text or "",
            "raw_data": item
        })

    return voices

def normalize_audio_file_base(file_base: str) -> list[str]:
    """
    根据 BWiki 可能存在的命名方式，生成多个候选音频文件基础名。

    重点解决类似：

    三月七-「存护」 发现敌方目标

    可能实际文件名为：

    三月七-发现敌方目标.mp3
    三月七•存护-发现敌方目标.mp3
    三月七·存护-发现敌方目标.mp3
    三月七-存护-发现敌方目标.mp3
    """
    file_base = file_base.strip()

    candidates = []

    def add(value: str):
        value = value.strip()
        value = re.sub(r"\s+", " ", value)
        if value and value not in candidates:
            candidates.append(value)

    add(file_base)

    # 去掉文件扩展名，防止页面里已经带了 .mp3
    if file_base.lower().endswith(".mp3"):
        add(file_base[:-4])

    # 处理：三月七-「存护」 发现敌方目标
    # 变成：
    # 三月七-发现敌方目标
    # 三月七•存护-发现敌方目标
    # 三月七·存护-发现敌方目标
    # 三月七・存护-发现敌方目标
    # 三月七-存护-发现敌方目标
    m = re.match(r"^(.*?)-「(.*?)」\s*(.+)$", file_base)
    if m:
        name = m.group(1).strip()
        role = m.group(2).strip()
        title = m.group(3).strip()

        add(f"{name}-{title}")
        add(f"{name} {title}")

        add(f"{name}•{role}-{title}")
        add(f"{name}·{role}-{title}")
        add(f"{name}・{role}-{title}")
        add(f"{name}-{role}-{title}")

        add(f"{name}•{role} {title}")
        add(f"{name}·{role} {title}")
        add(f"{name}・{role} {title}")
        add(f"{name}-{role} {title}")

        add(f"{name}-「{role}」-{title}")
        add(f"{name}-「{role}」{title}")

    # 处理：三月七•存护-发现敌方目标
    # 变成：
    # 三月七-发现敌方目标
    m = re.match(r"^(.*?)[•·・](.*?)-(.+)$", file_base)
    if m:
        name = m.group(1).strip()
        role = m.group(2).strip()
        title = m.group(3).strip()

        add(f"{name}-{title}")
        add(f"{name} {title}")

        add(f"{name}•{role}-{title}")
        add(f"{name}·{role}-{title}")
        add(f"{name}・{role}-{title}")
        add(f"{name}-{role}-{title}")

    # 处理：三月七-存护-发现敌方目标
    # 这个不能确定中间那个一定是命途，所以只做有限兜底
    parts = file_base.split("-")
    if len(parts) >= 3:
        name = parts[0].strip()
        maybe_title = "-".join(parts[2:]).strip()
        if name and maybe_title:
            add(f"{name}-{maybe_title}")
            add(f"{name} {maybe_title}")

    # 特殊符号互换
    more_candidates = []
    for item in candidates:
        variants = [
            item,
            item.replace("•", "·"),
            item.replace("•", "・"),
            item.replace("•", "-"),
            item.replace("•", ""),
            item.replace("·", "•"),
            item.replace("·", "・"),
            item.replace("·", "-"),
            item.replace("·", ""),
            item.replace("・", "•"),
            item.replace("・", "·"),
            item.replace("・", "-"),
            item.replace("・", ""),
            item.replace("「", ""),
            item.replace("」", ""),
        ]

        for v in variants:
            v = v.strip()
            v = re.sub(r"\s+", " ", v)
            if v and v not in more_candidates:
                more_candidates.append(v)

    for item in more_candidates:
        add(item)

    return candidates

def query_images_by_prefix(file_base: str) -> list[dict]:
    """
    通过 BWiki MediaWiki API 根据文件名前缀查找文件。

    加强版：
    1. 服务器报 567 不再让程序崩溃
    2. ailimit 从 500 改为 50，减少 BWiki API 压力
    3. 请求失败时返回空列表
    """
    params = {
        "action": "query",
        "list": "allimages",
        "aiprefix": file_base,
        "ailimit": 50,
        "aiprop": "url",
        "format": "json"
    }

    try:
        response = http_get(API_URL, params=params, headers=HEADERS, timeout=30)

        if response.status_code != 200:
            if DEBUG:
                print(f"查询文件失败，服务器状态码：{response.status_code}")
                print(f"查询前缀：{file_base}")
            return []

        data = response.json()
        images = data.get("query", {}).get("allimages", [])

        return images

    except requests.exceptions.RequestException as e:
        if DEBUG:
            print(f"查询文件请求失败：{file_base}")
            print(f"错误信息：{e}")
        return []

    except Exception as e:
        if DEBUG:
            print(f"查询文件发生未知错误：{file_base}")
            print(f"错误信息：{e}")
        return []

def find_audio_url(file_base: str, language: str, fallback_default: bool = False):
    """
    查找指定语种的音频真实下载地址。

    加强版：
    1. 支持特殊符号兜底，例如 • / · / ・
    2. 支持 三月七-「存护」 发现敌方目标 这种格式转换
    3. BWiki API 报错时不会中断整个程序
    4. 找不到就返回 None，而不是崩溃
    """
    lang_config = LANGUAGE_CONFIG[language]
    suffixes = lang_config["filename_suffixes"]
    keywords = lang_config["keywords"]

    # 生成多个候选基础文件名
    file_base_candidates = normalize_audio_file_base(file_base)

    # 查询前缀候选
    prefix_candidates = []

    for base in file_base_candidates:
        if base not in prefix_candidates:
            prefix_candidates.append(base)

        # 如果包含特殊符号，也尝试只取前半段
        # 例如 三月七-关于自己•过去 -> 三月七-关于自己
        for sep in ["•", "·", "・"]:
            if sep in base:
                prefix = base.split(sep)[0].strip()
                if prefix and prefix not in prefix_candidates:
                    prefix_candidates.append(prefix)

    prefix_candidates = list(dict.fromkeys(prefix_candidates))

    all_images = []

    for prefix in prefix_candidates:
        images = query_images_by_prefix(prefix)

        if images:
            all_images.extend(images)

        # 防止请求太快
        time.sleep(0.05)

    if not all_images:
        if DEBUG:
            print("未查询到任何文件，尝试过的前缀：")
            for p in prefix_candidates:
                print(f"  {p}")
        return None, None

    # 去重
    image_map = {}
    for image in all_images:
        name = image.get("name", "")
        if name:
            image_map[name] = image

    mp3_images = []
    for image in image_map.values():
        name = image.get("name", "")
        if name.lower().endswith(".mp3"):
            mp3_images.append(image)

    if not mp3_images:
        if DEBUG:
            print("查询到了文件，但没有 mp3 文件。文件列表：")
            for image in image_map.values():
                print("  " + image.get("name", ""))
        return None, None

    # 1. 优先精确匹配
    for base in file_base_candidates:
        for suffix in suffixes:
            exact_name = f"{base}{suffix}.mp3"

            for image in mp3_images:
                if image.get("name") == exact_name:
                    return image.get("url"), image.get("name")

    # 2. 中文特殊处理：中文通常就是无后缀文件
    if language == "zh":
        for base in file_base_candidates:
            exact_name = f"{base}.mp3"

            for image in mp3_images:
                if image.get("name") == exact_name:
                    return image.get("url"), image.get("name")

    # 3. 对所有候选基础名做包含匹配
    # 例如候选是 三月七-发现敌方目标
    # 实际文件名可能是 三月七-发现敌方目标-中文.mp3
    for base in file_base_candidates:
        for image in mp3_images:
            name = image.get("name", "")

            if base in name:
                # 中文优先无后缀或含中文关键词
                if language == "zh":
                    return image.get("url"), image.get("name")

                lower_name = name.lower()
                for keyword in keywords:
                    if keyword.lower() in lower_name:
                        return image.get("url"), image.get("name")

    # 4. 按关键词模糊匹配
    for image in mp3_images:
        name = image.get("name", "")
        lower_name = name.lower()

        for keyword in keywords:
            if keyword.lower() in lower_name:
                return image.get("url"), image.get("name")

    # 5. 如果允许回退，则下载第一个 mp3
    if fallback_default:
        return mp3_images[0].get("url"), mp3_images[0].get("name")

    if DEBUG:
        print("找到了 mp3，但没有匹配到指定语种。")
        print("原始 file_base：", file_base)
        print("候选 file_base：")
        for base in file_base_candidates:
            print("  " + base)

        print("找到的 mp3 文件：")
        for image in mp3_images:
            print("  " + image.get("name", ""))

    return None, None

def download_file(url: str, filepath: str):
    """
    下载文件
    """
    response = http_get(url, headers=HEADERS, timeout=60)
    response.raise_for_status()

    with open(filepath, "wb") as f:
        f.write(response.content)

    return len(response.content)

def save_text_file(filepath: str, text: str):
    """
    保存语音文本
    """
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(text)

def download_character_voices(character_name: str, language: str, fallback_default: bool = False):
    """
    下载单个角色的指定语种语音
    """
    lang_display = LANGUAGE_CONFIG[language]["display"]

    save_dir = os.path.join("voices", character_name, lang_display)
    os.makedirs(save_dir, exist_ok=True)

    print("=" * 60)
    print(f"角色：{character_name}")
    print(f"语种：{lang_display}")
    print(f"保存目录：{save_dir}")
    print("=" * 60)

    print(f"正在读取 BWiki 页面：{character_name}/语音")

    try:
        raw_text = get_raw_wiki_text(character_name)
    except Exception as e:
        print(f"读取 BWiki 页面失败：{e}")
        return

    voices = parse_voice_items(raw_text, language)

    print(f"解析到语音条目数量：{len(voices)}")

    if not voices:
        print("没有解析到语音条目。请检查角色名是否正确。")
        return

    success_count = 0
    fail_count = 0

    for index, item in enumerate(voices, start=1):
        title = item["title"]
        file_base = item["file_base"]
        text = item["text"]

        print(f"\n[{index}/{len(voices)}] {title}")
        print(f"语音文件名基础名：{file_base}")

        if DEBUG:
            print("候选文件名基础名：")
            for candidate in normalize_audio_file_base(file_base):
                print(f"  {candidate}")

        if text:
            print(f"文本：{text[:80]}...")
        else:
            print("文本：无")

        audio_url, real_audio_name = find_audio_url(
            file_base=file_base,
            language=language,
            fallback_default=fallback_default
        )

        if not audio_url:
            print(f"未找到 {lang_display} 音频文件：{file_base}")
            fail_count += 1
            continue

        filename_base = safe_filename(f"{index:03d}_{title}")

        audio_filename = f"{filename_base}.mp3"
        text_filename = f"{filename_base}.txt"

        audio_filepath = os.path.join(save_dir, audio_filename)
        text_filepath = os.path.join(save_dir, text_filename)

        try:
            size = download_file(audio_url, audio_filepath)
            save_text_file(text_filepath, text)

            print(f"匹配到文件：{real_audio_name}")
            print(f"已下载音频：{audio_filepath}")
            print(f"已保存文本：{text_filepath}")
            print(f"大小：{size} 字节")

            success_count += 1
        except Exception as e:
            print(f"下载失败：{e}")
            fail_count += 1

        time.sleep(0.3)

    print("\n下载完成")
    print(f"角色：{character_name}")
    print(f"语种：{lang_display}")
    print(f"成功：{success_count}")
    print(f"失败：{fail_count}")
    print(f"保存目录：{save_dir}")

def parse_character_names(text: str) -> list[str]:
    """
    解析多个角色名。

    支持：
    赛飞儿
    赛飞儿,彦卿,三月七
    赛飞儿，彦卿，三月七
    """
    text = text.replace("，", ",")
    names = []

    for name in text.split(","):
        name = name.strip()
        if name:
            names.append(name)

    return names

def interactive_input():
    """
    交互式输入。
    如果用户没有传命令行参数，就走这里。
    """
    print("BWiki 角色语音下载工具")
    print("-" * 40)

    character_text = input("请输入角色名，多个角色用逗号隔开，例如 赛飞儿,彦卿,三月七：").strip()

    if not character_text:
        character_names = DEFAULT_CHARACTER_NAMES
    else:
        character_names = parse_character_names(character_text)

    print()
    print("请选择语种：")
    print("1. 中文")
    print("2. 日文")
    print("3. 英文")
    print("4. 韩文")
    print()
    print("也可以输入：zh / ja / en / ko")
    print()

    language_text = input("请输入语种，默认 zh：").strip()

    if not language_text:
        language = DEFAULT_LANGUAGE
    elif language_text == "1":
        language = "zh"
    elif language_text == "2":
        language = "ja"
    elif language_text == "3":
        language = "en"
    elif language_text == "4":
        language = "ko"
    else:
        language = normalize_language(language_text)

    if language not in LANGUAGE_CONFIG:
        print(f"不支持的语种：{language_text}")
        print("将使用默认中文。")
        language = "zh"

    fallback_text = input("如果找不到指定语种音频，是否下载默认音频？y/n，默认 n：").strip().lower()
    fallback_default = fallback_text in ["y", "yes", "是", "1"]

    return character_names, language, fallback_default

def build_arg_parser():
    """
    命令行参数
    """
    parser = argparse.ArgumentParser(description="BWiki 角色语音下载工具")

    parser.add_argument(
        "-c",
        "--characters",
        type=str,
        help="角色名，多个角色用逗号隔开，例如：赛飞儿,彦卿,三月七"
    )

    parser.add_argument(
        "-l",
        "--language",
        type=str,
        default=None,
        help="语种：zh 中文，ja 日文，en 英文，ko 韩文"
    )

    parser.add_argument(
        "--fallback-default",
        action="store_true",
        help="如果找不到指定语种音频，则下载默认音频"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="显示调试信息"
    )

    return parser

def main():
    global DEBUG

    parser = build_arg_parser()
    args = parser.parse_args()

    DEBUG = args.debug

    # 如果没有传角色和语种，就使用交互式输入
    if not args.characters and not args.language:
        character_names, language, fallback_default = interactive_input()
    else:
        if args.characters:
            character_names = parse_character_names(args.characters)
        else:
            character_names = DEFAULT_CHARACTER_NAMES

        if args.language:
            language = normalize_language(args.language)
        else:
            language = DEFAULT_LANGUAGE

        if language not in LANGUAGE_CONFIG:
            print(f"不支持的语种：{args.language}")
            print("支持的语种：zh / ja / en / ko")
            return

        fallback_default = args.fallback_default

    for character_name in character_names:
        download_character_voices(
            character_name=character_name,
            language=language,
            fallback_default=fallback_default
        )

if __name__ == "__main__":
    main()