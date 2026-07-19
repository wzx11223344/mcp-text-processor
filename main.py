"""
文本处理MCP服务器 — Text Processing MCP Server
提供22个文本处理工具：格式转换、编码安全、正则模式、差异合并、格式美化、分析检测
纯Python标准库实现，无第三方依赖
"""

import re
import json
import base64
import hashlib
import zlib
import math
import html as html_mod
import io
import csv
import xml.etree.ElementTree as ET
import textwrap
from collections import Counter, OrderedDict
from typing import Optional
from urllib.parse import quote, unquote

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("text-processor")

# ============================================================
# 工具1: markdown_to_html — Markdown→HTML转换器
# ============================================================
@mcp.tool()
def markdown_to_html(markdown_text: str) -> str:
    """将Markdown文本转换为HTML。支持标题、列表、粗斜体、代码、链接、图片、表格、引用块。

    Args:
        markdown_text: 要转换的Markdown文本内容

    Returns:
        HTML格式的字符串
    """
    lines = markdown_text.split('\n')
    html_lines = []
    i = 0
    in_code_block = False
    code_lang = ""
    code_content = []

    while i < len(lines):
        line = lines[i]

        # 代码块 ``` ... ```
        if line.strip().startswith('```'):
            if not in_code_block:
                in_code_block = True
                code_lang = line.strip()[3:].strip()
                code_content = []
            else:
                in_code_block = False
                lang_attr = f' class="language-{code_lang}"' if code_lang else ''
                code_html = html_mod.escape('\n'.join(code_content))
                html_lines.append(f'<pre><code{lang_attr}>{code_html}</code></pre>')
            i += 1
            continue

        if in_code_block:
            code_content.append(line)
            i += 1
            continue

        # 空行
        if not line.strip():
            html_lines.append('')
            i += 1
            continue

        # 引用块 >
        if line.strip().startswith('> '):
            quote_text = line.strip()[2:]
            html_lines.append(f'<blockquote><p>{_inline_md_to_html(quote_text)}</p></blockquote>')
            i += 1
            continue

        if line.strip() == '>':
            html_lines.append('<blockquote></blockquote>')
            i += 1
            continue

        # 标题
        heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
        if heading_match:
            level = len(heading_match.group(1))
            text = _inline_md_to_html(heading_match.group(2))
            html_lines.append(f'<h{level}>{text}</h{level}>')
            i += 1
            continue

        # 水平线
        if re.match(r'^[-*_]{3,}\s*$', line.strip()):
            html_lines.append('<hr>')
            i += 1
            continue

        # 无序列表
        if re.match(r'^[\s]*[-*+]\s+', line):
            items = []
            while i < len(lines) and re.match(r'^[\s]*[-*+]\s+', lines[i]):
                item_text = re.sub(r'^[\s]*[-*+]\s+', '', lines[i])
                items.append(_inline_md_to_html(item_text))
                i += 1
            for item in items:
                html_lines.append(f'<li>{item}</li>')
            html_lines.append('')
            continue

        # 有序列表
        if re.match(r'^[\s]*\d+\.\s+', line):
            items = []
            while i < len(lines) and re.match(r'^[\s]*\d+\.\s+', lines[i]):
                item_text = re.sub(r'^[\s]*\d+\.\s+', '', lines[i])
                items.append(_inline_md_to_html(item_text))
                i += 1
            html_lines.append('<ol>')
            for item in items:
                html_lines.append(f'  <li>{item}</li>')
            html_lines.append('</ol>')
            continue

        # 表格
        if '|' in line and i + 1 < len(lines) and re.match(r'^[\s]*\|?[\s]*[-:]+\|', lines[i + 1]):
            html_lines.append('<table>')
            # 表头
            header_cells = [c.strip() for c in line.strip().strip('|').split('|')]
            html_lines.append('  <thead><tr>')
            for cell in header_cells:
                html_lines.append(f'    <th>{_inline_md_to_html(cell)}</th>')
            html_lines.append('  </tr></thead>')
            i += 2
            # 表体
            html_lines.append('  <tbody>')
            while i < len(lines) and '|' in lines[i]:
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                html_lines.append('    <tr>')
                for cell in cells:
                    html_lines.append(f'      <td>{_inline_md_to_html(cell)}</td>')
                html_lines.append('    </tr>')
                i += 1
            html_lines.append('  </tbody>')
            html_lines.append('</table>')
            continue

        # 普通段落
        html_lines.append(f'<p>{_inline_md_to_html(line)}</p>')
        i += 1

    return '\n'.join(html_lines)


def _inline_md_to_html(text: str) -> str:
    """将Markdown内联语法转换为HTML"""
    # 图片 ![alt](url)
    text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1">', text)
    # 链接 [text](url)
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', text)
    # 粗斜体 ***text***
    text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<strong><em>\1</em></strong>', text)
    # 粗体 **text**
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    # 斜体 *text*
    text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
    # 行内代码 `code`
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    # HTML转义其余部分
    return text


# ============================================================
# 工具2: html_to_text — HTML→纯文本
# ============================================================
@mcp.tool()
def html_to_text(html_text: str) -> str:
    """将HTML转换为纯文本。去除标签、解码实体、规范化空白。

    Args:
        html_text: 要转换的HTML文本

    Returns:
        纯文本内容
    """
    # 移除注释
    text = re.sub(r'<!--.*?-->', '', html_text, flags=re.DOTALL)

    # 块级标签换行
    for tag in ['p', 'div', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
                'tr', 'li', 'blockquote', 'section', 'article', 'nav',
                'header', 'footer', 'ol', 'ul', 'table', 'pre']:
        text = re.sub(rf'</?{tag}[^>]*>', '\n', text, flags=re.IGNORECASE)

    # 移除所有剩余标签
    text = re.sub(r'<[^>]+>', '', text)

    # 解码HTML实体
    text = html_mod.unescape(text)

    # 合并多个空白/换行
    text = re.sub(r'[ \t]+\n', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' +\n', '\n', text)
    text = re.sub(r'^[ \t]+', '', text, flags=re.MULTILINE)

    return text.strip()


# ============================================================
# 工具3: json_formatter — JSON格式化
# ============================================================
@mcp.tool()
def json_formatter(
    json_text: str,
    indent: int = 2,
    sort_keys: bool = False,
    compact: bool = False
) -> str:
    """格式化、验证和美化JSON文本。

    Args:
        json_text: 输入的JSON字符串
        indent: 缩进空格数（默认2）
        sort_keys: 是否按键排序（默认False）
        compact: 压缩模式，去除所有空白（默认False）

    Returns:
        格式化后的JSON字符串
    """
    # 先尝试解析
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as e:
        return f"**JSON解析错误**: {e}\n\n```\n位置: 第 {e.lineno} 行, 第 {e.colno} 列\n```"

    if compact:
        return json.dumps(data, ensure_ascii=False, separators=(',', ':'), sort_keys=sort_keys)

    return json.dumps(data, ensure_ascii=False, indent=indent, sort_keys=sort_keys)


# ============================================================
# 工具4: csv_processor — CSV处理
# ============================================================
@mcp.tool()
def csv_processor(
    csv_text: str,
    output_format: str = 'markdown',
    delimiter: str = ',',
    has_header: bool = True
) -> str:
    """处理CSV文本，转换为指定格式。

    Args:
        csv_text: CSV文本内容
        output_format: 输出格式 - markdown / html / json / aligned
        delimiter: 分隔符（默认逗号）
        has_header: 是否有表头（默认True）

    Returns:
        转换后的文本
    """
    reader = csv.reader(io.StringIO(csv_text), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return "**错误**: CSV内容为空"

    max_cols = max(len(r) for r in rows) if rows else 0

    if output_format == 'json':
        if has_header and len(rows) >= 1:
            headers = rows[0]
            data = []
            for row in rows[1:]:
                obj = {}
                for i, val in enumerate(row):
                    obj[headers[i] if i < len(headers) else f'col{i}'] = val
                data.append(obj)
            return json.dumps(data, ensure_ascii=False, indent=2)
        else:
            return json.dumps(rows, ensure_ascii=False, indent=2)

    if output_format == 'html':
        parts = ['<table>']
        start = 0
        if has_header and len(rows) > 0:
            parts.append('  <thead><tr>')
            for cell in rows[0]:
                parts.append(f'    <th>{html_mod.escape(cell)}</th>')
            parts.append('  </tr></thead>')
            start = 1
        parts.append('  <tbody>')
        for row in rows[start:]:
            parts.append('    <tr>')
            for cell in row:
                parts.append(f'      <td>{html_mod.escape(cell)}</td>')
            parts.append('    </tr>')
        parts.append('  </tbody>')
        parts.append('</table>')
        return '\n'.join(parts)

    if output_format == 'aligned':
        col_widths = [0] * max_cols
        for row in rows:
            for i, cell in enumerate(row):
                if i < max_cols:
                    col_widths[i] = max(col_widths[i], len(cell))
        result_lines = []
        for row_idx, row in enumerate(rows):
            parts = []
            for i, cell in enumerate(row):
                parts.append(cell.ljust(col_widths[i]))
            result_lines.append('  '.join(parts))
            if has_header and row_idx == 0:
                sep = '  '.join('-' * w for w in col_widths)
                result_lines.append(sep)
        return '\n'.join(result_lines)

    # 默认 markdown 表格
    parts = []
    start = 0
    if has_header and len(rows) > 0:
        parts.append('| ' + ' | '.join(rows[0]) + ' |')
        parts.append('| ' + ' | '.join('---' for _ in rows[0]) + ' |')
        start = 1
    for row in rows[start:]:
        padded = [cell if i < len(row) else '' for i, cell in enumerate(row)]
        if len(padded) < max_cols:
            padded.extend([''] * (max_cols - len(padded)))
        parts.append('| ' + ' | '.join(padded[:max_cols]) + ' |')
    return '\n'.join(parts)


# ============================================================
# 工具5: xml_to_dict — XML解析
# ============================================================
@mcp.tool()
def xml_to_dict(xml_text: str) -> str:
    """将XML文本解析为Python字典并以JSON格式输出。

    Args:
        xml_text: XML文本内容

    Returns:
        JSON格式的字典表示
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        return f"**XML解析错误**: {e}"

    def _element_to_dict(elem):
        """将XML元素递归转换为字典"""
        result = OrderedDict()
        # 属性
        if elem.attrib:
            result['@attributes'] = dict(elem.attrib)

        # 子元素
        children = list(elem)
        if children:
            child_dict = OrderedDict()
            for child in children:
                child_data = _element_to_dict(child)
                tag = child.tag
                if tag in child_dict:
                    if not isinstance(child_dict[tag], list):
                        child_dict[tag] = [child_dict[tag]]
                    child_dict[tag].append(child_data)
                else:
                    child_dict[tag] = child_data
            result.update(child_dict)
        elif elem.text and elem.text.strip():
            result['#text'] = elem.text.strip()

        # 标签名
        return {elem.tag: result}

    result = _element_to_dict(root)
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================
# 工具6: base64_codec — Base64编解码
# ============================================================
@mcp.tool()
def base64_codec(
    text: str,
    mode: str = 'encode',
    variant: str = 'standard',
    is_file: bool = False
) -> str:
    """Base64编解码，支持三种变体。

    Args:
        text: 要编解码的文本（或Base64字符串）
        mode: encode / decode
        variant: standard / url_safe / mime
        is_file: 输入是否为文件路径（暂不支持，保留参数）

    Returns:
        编解码结果
    """
    if is_file:
        return "**提示**: 文件模式暂不支持，请直接输入文本内容"

    try:
        if mode == 'encode':
            data = text.encode('utf-8')
            if variant == 'url_safe':
                result = base64.urlsafe_b64encode(data).decode('ascii')
            elif variant == 'mime':
                raw = base64.b64encode(data).decode('ascii')
                lines = [raw[i:i+76] for i in range(0, len(raw), 76)]
                result = '\n'.join(lines)
            else:
                result = base64.b64encode(data).decode('ascii')
        elif mode == 'decode':
            if variant == 'mime':
                text = text.replace('\n', '').replace('\r', '')
            try:
                if variant == 'url_safe':
                    data = base64.urlsafe_b64decode(text)
                else:
                    data = base64.b64decode(text)
            except Exception:
                return "**错误**: 无效的Base64输入"
            result = data.decode('utf-8', errors='replace')
        else:
            return "**错误**: mode 必须是 'encode' 或 'decode'"

        return result
    except Exception as e:
        return f"**错误**: {e}"


# ============================================================
# 工具7: hash_calculator — 哈希计算
# ============================================================
@mcp.tool()
def hash_calculator(
    text: str,
    algorithm: str = 'sha256',
    input_is_file: bool = False
) -> str:
    """计算文本或文件的哈希值。支持MD5/SHA1/SHA256/SHA512/CRC32。

    Args:
        text: 要计算哈希的文本（或文件路径，当input_is_file=True时）
        algorithm: 算法 - md5 / sha1 / sha256 / sha512 / crc32
        input_is_file: 是否将text视为文件路径

    Returns:
        哈希计算结果
    """
    if input_is_file:
        try:
            with open(text, 'rb') as f:
                data = f.read()
        except FileNotFoundError:
            return f"**错误**: 文件未找到: {text}"
        except Exception as e:
            return f"**错误**: 无法读取文件: {e}"
    else:
        data = text.encode('utf-8')

    algo_lower = algorithm.lower()

    try:
        if algo_lower == 'md5':
            h = hashlib.md5(data).hexdigest()
        elif algo_lower == 'sha1':
            h = hashlib.sha1(data).hexdigest()
        elif algo_lower == 'sha256':
            h = hashlib.sha256(data).hexdigest()
        elif algo_lower == 'sha512':
            h = hashlib.sha512(data).hexdigest()
        elif algo_lower == 'crc32':
            h = format(zlib.crc32(data) & 0xFFFFFFFF, '08x')
        else:
            return f"**错误**: 不支持的算法 '{algorithm}'，可选: md5/sha1/sha256/sha512/crc32"

        return f"**算法**: {algorithm.upper()}\n**哈希值**: `{h}`\n**长度**: {len(h)} 字符\n**二进制长度**: {len(h)//2} 字节"
    except Exception as e:
        return f"**错误**: {e}"


# ============================================================
# 工具8: simple_encrypt — 简单加密
# ============================================================
@mcp.tool()
def simple_encrypt(
    text: str,
    cipher: str = 'caesar',
    mode: str = 'encrypt',
    key: str = '3',
    analyze: bool = False
) -> str:
    """简单加密/解密工具。支持凯撒/Vigenère/XOR密码，以及频率分析。

    Args:
        text: 要处理或分析的文本
        cipher: 密码类型 - caesar / vigenere / xor
        mode: encrypt / decrypt / analyze
        key: 密钥（凯撒密码时为偏移量数字）
        analyze: 是否进行频率分析

    Returns:
        加密/解密/分析结果
    """
    result = ""

    if cipher == 'caesar':
        try:
            shift = int(key)
        except ValueError:
            shift = sum(ord(c) for c in key) % 26

        if mode == 'analyze' or analyze:
            return _frequency_analysis(text)

        result = _caesar_cipher(text, shift, mode == 'decrypt')

    elif cipher == 'vigenere':
        if not key:
            return "**错误**: Vigenère密码需要密钥"
        if mode == 'analyze' or analyze:
            return _frequency_analysis(text)
        result = _vigenere_cipher(text, key, mode == 'decrypt')

    elif cipher == 'xor':
        if not key:
            return "**错误**: XOR密码需要密钥"
        key_bytes = key.encode('utf-8')
        text_bytes = text.encode('utf-8')
        result_bytes = bytes(
            text_bytes[i] ^ key_bytes[i % len(key_bytes)]
            for i in range(len(text_bytes))
        )
        if mode == 'encrypt':
            result = result_bytes.hex()
        else:
            try:
                result = result_bytes.decode('utf-8')
            except UnicodeDecodeError:
                result = result_bytes.hex()
    else:
        return f"**错误**: 不支持的密码类型 '{cipher}'"

    return f"**密码类型**: {cipher.title()}\n**模式**: {mode}\n**密钥**: {key}\n\n**结果**:\n```\n{result}\n```"


def _caesar_cipher(text: str, shift: int, decrypt: bool = False) -> str:
    """凯撒密码实现"""
    if decrypt:
        shift = -shift
    result = []
    for ch in text:
        if 'a' <= ch <= 'z':
            result.append(chr((ord(ch) - ord('a') + shift) % 26 + ord('a')))
        elif 'A' <= ch <= 'Z':
            result.append(chr((ord(ch) - ord('A') + shift) % 26 + ord('A')))
        else:
            result.append(ch)
    return ''.join(result)


def _vigenere_cipher(text: str, key: str, decrypt: bool = False) -> str:
    """Vigenère密码实现"""
    key = key.upper()
    result = []
    key_idx = 0
    for ch in text:
        if 'A' <= ch <= 'Z':
            shift = ord(key[key_idx % len(key)]) - ord('A')
            if decrypt:
                shift = -shift
            result.append(chr((ord(ch) - ord('A') + shift) % 26 + ord('A')))
            key_idx += 1
        elif 'a' <= ch <= 'z':
            shift = ord(key[key_idx % len(key)]) - ord('A')
            if decrypt:
                shift = -shift
            result.append(chr((ord(ch) - ord('a') + shift) % 26 + ord('a')))
            key_idx += 1
        else:
            result.append(ch)
    return ''.join(result)


def _frequency_analysis(text: str) -> str:
    """频率分析，辅助破译"""
    letters = [c.lower() for c in text if c.isalpha()]
    total = len(letters)
    if total == 0:
        return "**频率分析**: 文本中没有字母字符"

    freq = Counter(letters)
    sorted_freq = freq.most_common()

    # 英文频率表
    eng_freq = 'etaoinshrdlcumwfgypbvkjxqz'

    lines = [
        "## 频率分析结果",
        "",
        "**字母频率 (按出现次数排序):**",
        "| 字母 | 次数 | 频率 | 累计频率 |",
        "|------|------|------|----------|"
    ]
    cum = 0
    for ch, count in sorted_freq:
        pct = count / total * 100
        cum += pct
        lines.append(f"| {ch} | {count} | {pct:.2f}% | {cum:.2f}% |")

    lines.extend([
        "",
        f"**文本长度**: {total} 个字母",
        f"**最常用字母**: {sorted_freq[0][0]} ({sorted_freq[0][1]}次)",
        "",
        "**破译提示**:",
        f"- 英语中最常见的字母是 E (约12.7%)，您的最常用字母是 '{sorted_freq[0][0]}'",
        f"- 尝试凯撒偏移 = (ord('{sorted_freq[0][0]}') - ord('e')) % 26",
        f"  => 偏移量: {(ord(sorted_freq[0][0]) - ord('e')) % 26}",
        f"- 也可尝试偏移 {(ord(sorted_freq[0][0]) - ord('a')) % 26} (假设为a的加密)",
    ])
    return '\n'.join(lines)


# ============================================================
# 工具9: text_compressor — 文本压缩
# ============================================================
@mcp.tool()
def text_compressor(
    text: str,
    algorithm: str = 'huffman',
    mode: str = 'compress'
) -> str:
    """文本压缩工具。支持游程编码(RLE)、LZ77简化、霍夫曼编码。

    Args:
        text: 要压缩或解压的文本
        algorithm: 算法 - rle / lz77 / huffman
        mode: compress / decompress

    Returns:
        压缩/解压结果
    """
    if algorithm == 'rle':
        return _rle_compress(text, mode)
    elif algorithm == 'lz77':
        return _lz77_compress(text, mode)
    elif algorithm == 'huffman':
        return _huffman_compress(text, mode)
    else:
        return f"**错误**: 不支持的算法 '{algorithm}'"


def _rle_compress(text: str, mode: str) -> str:
    """游程编码RLE"""
    if mode == 'compress':
        if not text:
            return "**RLE压缩**:\n空输入"
        result = []
        count = 1
        for i in range(1, len(text)):
            if text[i] == text[i - 1]:
                count += 1
            else:
                if count > 1 or text[i - 1] in '#0123456789':
                    result.append(f'{text[i - 1]}#{count}')
                else:
                    result.append(text[i - 1])
                count = 1
        # 处理最后一个字符
        if count > 1 or text[-1] in '#0123456789':
            result.append(f'{text[-1]}#{count}')
        else:
            result.append(text[-1])

        compressed = ''.join(result)
        ratio = len(compressed) / len(text) * 100 if len(text) > 0 else 0
        return (
            f"**RLE压缩**:\n\n"
            f"**原始长度**: {len(text)} 字符\n"
            f"**压缩后长度**: {len(compressed)} 字符\n"
            f"**压缩率**: {ratio:.1f}%\n\n"
            f"**结果**:\n```\n{compressed}\n```"
        )
    else:
        # 解压
        result = []
        i = 0
        while i < len(text):
            if i + 2 < len(text) and text[i + 1] == '#':
                ch = text[i]
                count_str = ''
                j = i + 2
                while j < len(text) and text[j].isdigit():
                    count_str += text[j]
                    j += 1
                if count_str:
                    result.append(ch * int(count_str))
                    i = j
                else:
                    result.append(ch)
                    i += 1
            else:
                result.append(text[i])
                i += 1
        return f"**RLE解压**:\n```\n{''.join(result)}\n```"


def _lz77_compress(text: str, mode: str) -> str:
    """LZ77简化版 - 只支持压缩"""
    if mode == 'decompress':
        return "**提示**: LZ77解压缩暂不支持的简化实现"

    if not text:
        return "**LZ77压缩**:\n空输入"

    window_size = 12
    lookahead_size = 6
    result = []
    i = 0

    while i < len(text):
        match_len = 0
        match_dist = 0
        start = max(0, i - window_size)

        for j in range(start, i):
            k = 0
            while (i + k < len(text) and j + k < i
                   and text[j + k] == text[i + k]
                   and k < lookahead_size):
                k += 1
            if k > match_len:
                match_len = k
                match_dist = i - j

        if match_len >= 2:
            result.append(f'<{match_dist},{match_len}>')
            i += match_len
        else:
            result.append(text[i])
            i += 1

    compressed = ''.join(result)
    ratio = len(compressed) / len(text) * 100 if len(text) > 0 else 0
    return (
        f"**LZ77压缩 (简化版)**:\n\n"
        f"**原始长度**: {len(text)} 字符\n"
        f"**压缩后长度**: {len(compressed)} 字符\n"
        f"**压缩率**: {ratio:.1f}%\n\n"
        f"**结果**:\n```\n{compressed}\n```"
    )


def _huffman_compress(text: str, mode: str) -> str:
    """霍夫曼编码"""
    if not text:
        return "**霍夫曼编码**:\n空输入"

    # 统计频率
    freq = Counter(text)

    if mode == 'decompress':
        return "**提示**: 霍夫曼解压缩需要编码表，当前仅支持压缩演示"

    # 构建霍夫曼树节点
    class _HuffNode:
        def __init__(self, char=None, freq=0, left=None, right=None):
            self.char = char
            self.freq = freq
            self.left = left
            self.right = right

    nodes = [_HuffNode(char=c, freq=f) for c, f in freq.items()]
    nodes.sort(key=lambda n: n.freq)

    while len(nodes) > 1:
        left = nodes.pop(0)
        right = nodes.pop(0)
        parent = _HuffNode(freq=left.freq + right.freq, left=left, right=right)
        nodes.append(parent)
        nodes.sort(key=lambda n: n.freq)

    root = nodes[0] if nodes else None

    # 生成编码表
    codes = {}

    def _build_codes(node, prefix=''):
        if node is None:
            return
        if node.char is not None:
            codes[node.char] = prefix or '0'
        else:
            _build_codes(node.left, prefix + '0')
            _build_codes(node.right, prefix + '1')

    _build_codes(root)

    # 编码
    encoded = ''.join(codes[ch] for ch in text)
    original_bits = len(text) * 8
    compressed_bits = len(encoded)
    ratio = compressed_bits / original_bits * 100

    # 编码表信息
    code_table_lines = ['| 字符 | 频率 | 编码 |', '|------|------|------|']
    for ch, count in freq.most_common():
        display = ch if ch != '\n' else '\\n'
        display = display if ch != ' ' else "' '"
        code_table_lines.append(f'| {display} | {count} | {codes[ch]} |')

    return (
        f"**霍夫曼编码**:\n\n"
        f"**字符数**: {len(text)}\n"
        f"**原始大小**: {original_bits} 位\n"
        f"**压缩后大小**: {compressed_bits} 位\n"
        f"**压缩率**: {ratio:.1f}%\n\n"
        f"**编码表**:\n" + '\n'.join(code_table_lines) + "\n\n"
        f"**编码结果**:\n```\n{encoded[:500]}{'...' if len(encoded) > 500 else ''}\n```"
    )


# ============================================================
# 工具10: regex_tester — 正则测试器
# ============================================================
@mcp.tool()
def regex_tester(
    pattern: str,
    text: str,
    replacement: str = '',
    flags: str = '',
    show_matches: bool = True
) -> str:
    """正则表达式测试工具。显示匹配结果、捕获组、位置、替换预览。

    Args:
        pattern: 正则表达式模式
        text: 要匹配的文本
        replacement: 替换文本（可选）
        flags: 标志位组合 - i(忽略大小写) m(多行) s(DOTALL) x(详细)
        show_matches: 是否显示详细匹配信息

    Returns:
        匹配/替换结果
    """
    # 解析flags
    re_flags = 0
    flag_desc = []
    for f in flags.lower():
        if f == 'i':
            re_flags |= re.IGNORECASE
            flag_desc.append('IGNORECASE')
        elif f == 'm':
            re_flags |= re.MULTILINE
            flag_desc.append('MULTILINE')
        elif f == 's':
            re_flags |= re.DOTALL
            flag_desc.append('DOTALL')
        elif f == 'x':
            re_flags |= re.VERBOSE
            flag_desc.append('VERBOSE')

    lines = [
        f"## 正则测试结果",
        "",
        f"**模式**: `{pattern}`",
        f"**文本长度**: {len(text)} 字符",
    ]
    if flag_desc:
        lines.append(f"**标志**: {', '.join(flag_desc)}")

    try:
        compiled = re.compile(pattern, re_flags)
    except re.error as e:
        lines.append(f"\n**语法错误**: {e}")
        return '\n'.join(lines)

    # 替换预览
    if replacement:
        try:
            new_text = compiled.sub(replacement, text)
            count = len(compiled.findall(text))  # 简单计数
            lines.extend([
                "",
                f"### 替换预览",
                f"**替换为**: `{replacement}`",
                f"**替换次数**: {count}",
                f"**结果**:",
                "```",
                new_text[:2000],
                "```" if len(new_text) <= 2000 else "``` (显示前2000字符)",
            ])
        except re.error as e:
            lines.append(f"\n**替换错误**: {e}")
        return '\n'.join(lines)

    # 查找所有匹配
    matches = list(compiled.finditer(text))

    if not matches:
        lines.append("\n**未找到匹配**")
        return '\n'.join(lines)

    lines.append(f"\n**匹配数**: {len(matches)}")

    if show_matches:
        for idx, m in enumerate(matches):
            start, end = m.span()
            matched = m.group()
            context_start = max(0, start - 20)
            context_end = min(len(text), end + 20)
            context = text[context_start:context_end]
            # 高亮匹配部分
            hl_start = start - context_start
            hl_end = end - context_start
            highlighted = (
                context[:hl_start] +
                '**' + context[hl_start:hl_end] + '**' +
                context[hl_end:]
            )

            lines.extend([
                "",
                f"### 匹配 #{idx + 1}",
                f"**位置**: [{start}, {end}) (长度 {end - start})",
                f"**上下文**: `...{highlighted}...`",
            ])

            # 全部分组
            for gidx in range(1, m.lastindex + 1) if m.lastindex else range(0):
                g_start, g_end = m.span(gidx)
                g_text = m.group(gidx)
                if g_text is not None:
                    if m.group(gidx) is not None:
                        lines.append(f"**组 {gidx}**: `{g_text}` \[{g_start}, {g_end})")

            # 命名组
            if m.groupdict():
                lines.append("\n**命名捕获组:**")
                for name, val in m.groupdict().items():
                    if val is not None:
                        lines.append(f"- `?P<{name}>`: `{val}`")

    return '\n'.join(lines)


# ============================================================
# 工具11: regex_builder — 正则构建器
# ============================================================
@mcp.tool()
def regex_builder(
    pattern_type: str,
    include_prefix: str = '',
    include_suffix: str = ''
) -> str:
    """从常见模式组合生成正则表达式。支持邮箱/URL/电话/日期/IP/数字等。

    Args:
        pattern_type: 模式类型 - email / url / phone / date / ip / number / chinese_id / all
        include_prefix: 可选前缀匹配
        include_suffix: 可选后缀匹配

    Returns:
        生成的正则表达式及说明
    """
    patterns = {
        'email': (
            r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
            '匹配标准电子邮件地址，包含用户名、@符号和域名'
        ),
        'url': (
            r'https?://[^\s/$.?#].[^\s]*',
            '匹配HTTP/HTTPS URL，包含协议和路径'
        ),
        'phone': (
            r'1[3-9]\d{9}',
            '匹配中国大陆手机号（11位，以1开头，第二位3-9）'
        ),
        'date': (
            r'\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?',
            '匹配YYYY-MM-DD / YYYY/MM/DD / YYYY年MM月DD日 格式日期'
        ),
        'ip': (
            r'(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)',
            '匹配IPv4地址，每个段0-255'
        ),
        'number': (
            r'-?\d+(?:\.\d+)?',
            '匹配整数和浮点数，含负数'
        ),
        'chinese_id': (
            r'[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]',
            '匹配中国大陆18位身份证号'
        ),
    }

    if pattern_type == 'all':
        lines = ["## 常用正则表达式库", ""]
        for ptype, (pat, desc) in patterns.items():
            full_pat = include_prefix + pat + include_suffix
            lines.extend([
                f"### {ptype}",
                f"**描述**: {desc}",
                f"**正则**: `{full_pat}`",
                "",
            ])
        return '\n'.join(lines)

    if pattern_type not in patterns:
        available = ', '.join(patterns.keys())
        return f"**错误**: 不支持的类型 '{pattern_type}'。可选: {available}"

    pat, desc = patterns[pattern_type]
    full_pat = include_prefix + pat + include_suffix

    return (
        f"## 正则表达式: {pattern_type}\n\n"
        f"**描述**: {desc}\n\n"
        f"**正则**: `{full_pat}`\n\n"
        f"**测试示例**:\n"
        f"```python\nimport re\npattern = r'{pat}'\n"
        f"matches = re.findall(pattern, text)\n```"
    )


# ============================================================
# 工具12: pattern_extractor — 模式提取
# ============================================================
@mcp.tool()
def pattern_extractor(
    text: str,
    pattern: str,
    deduplicate: bool = True,
    sort_by: str = 'first_occurrence',
    max_results: int = 100
) -> str:
    """批量正则提取+去重+排序+计数。

    Args:
        text: 要提取的文本
        pattern: 正则表达式模式
        deduplicate: 是否去重（默认True）
        sort_by: 排序方式 - first_occurrence / alpha / count
        max_results: 最大返回结果数

    Returns:
        提取结果
    """
    try:
        compiled = re.compile(pattern)
    except re.error as e:
        return f"**正则错误**: {e}"

    matches = compiled.findall(text)

    if not matches:
        return "**未找到匹配项**"

    # 处理多重捕获组 - 取第一个或合并
    if isinstance(matches[0], tuple):
        matches = [m[0] if m else '' for m in matches]

    total = len(matches)

    if deduplicate:
        counter = Counter(matches)
        unique_items = list(counter.items())
    else:
        unique_items = [(m, 1) for m in matches]

    if sort_by == 'count' and deduplicate:
        unique_items.sort(key=lambda x: (-x[1], x[0]))
    elif sort_by == 'alpha':
        unique_items.sort(key=lambda x: x[0])
    else:
        # first_occurrence - 维持原序
        if deduplicate:
            seen = set()
            ordered = []
            for m in matches:
                if m not in seen:
                    seen.add(m)
                    ordered.append((m, counter[m]))
            unique_items = ordered

    if max_results and len(unique_items) > max_results:
        unique_items = unique_items[:max_results]
        truncated = True
    else:
        truncated = False

    lines = [
        f"## 模式提取结果",
        "",
        f"**模式**: `{pattern}`",
        f"**总匹配数**: {total}",
        f"**唯一匹配数**: {len(unique_items)}",
        "",
        "| # | 匹配 | 出现次数 |",
        "|---|------|----------|"
    ]

    for idx, (item, count) in enumerate(unique_items, 1):
        display = item[:80] + '...' if len(item) > 80 else item
        lines.append(f"| {idx} | `{display}` | {count} |")

    if truncated:
        lines.append(f"\n*仅显示前 {max_results} 条结果*")

    return '\n'.join(lines)


# ============================================================
# 工具13: slug_generator — Slug生成
# ============================================================
@mcp.tool()
def slug_generator(
    text: str,
    separator: str = '-',
    max_length: int = 80,
    lowercase: bool = True
) -> str:
    """将文本转换为URL友好的slug。支持中文拼音映射、拉丁化。

    Args:
        text: 要转换的文本
        separator: 单词分隔符（默认连字符）
        max_length: 最大长度（默认80）
        lowercase: 是否转小写（默认True）

    Returns:
        生成的slug
    """
    # 简单中文拼音映射（常用字）
    pinyin_map = {
        '一': 'yi', '二': 'er', '三': 'san', '四': 'si', '五': 'wu',
        '六': 'liu', '七': 'qi', '八': 'ba', '九': 'jiu', '十': 'shi',
        '人': 'ren', '大': 'da', '小': 'xiao', '中': 'zhong', '国': 'guo',
        '我': 'wo', '你': 'ni', '他': 'ta', '她': 'ta', '们': 'men',
        '是': 'shi', '不': 'bu', '了': 'le', '在': 'zai', '有': 'you',
        '和': 'he', '与': 'yu', '的': 'de', '地': 'di', '得': 'de',
        '这': 'zhe', '那': 'na', '什': 'shen', '么': 'me', '怎': 'zen',
        '么': 'me', '吗': 'ma', '呢': 'ne', '啊': 'a', '吧': 'ba',
        '上': 'shang', '下': 'xia', '左': 'zuo', '右': 'you',
        '前': 'qian', '后': 'hou', '里': 'li', '外': 'wai',
        '开': 'kai', '关': 'guan', '来': 'lai', '去': 'qu',
        '好': 'hao', '坏': 'huai', '多': 'duo', '少': 'shao',
        '新': 'xin', '旧': 'jiu', '高': 'gao', '低': 'di', '长': 'chang',
        '短': 'duan', '远': 'yuan', '近': 'jin', '快': 'kuai', '慢': 'man',
        '天': 'tian', '地': 'di', '日': 'ri', '月': 'yue', '星': 'xing',
        '水': 'shui', '火': 'huo', '风': 'feng', '云': 'yun', '山': 'shan',
        '文': 'wen', '字': 'zi', '数': 'shu', '据': 'ju', '库': 'ku',
        '网': 'wang', '页': 'ye', '站': 'zhan', '链': 'lian', '接': 'jie',
        '编': 'bian', '程': 'cheng', '代': 'dai', '码': 'ma',
        '项': 'xiang', '目': 'mu', '管': 'guan', '理': 'li',
        '系': 'xi', '统': 'tong', '服': 'fu', '务': 'wu', '器': 'qi',
        '文': 'wen', '件': 'jian', '夹': 'jia', '路': 'lu', '径': 'jing',
        '版': 'ban', '本': 'ben', '工': 'gong', '具': 'ju',
        '测': 'ce', '试': 'shi', '开': 'kai', '发': 'fa',
        '设': 'she', '计': 'ji', '部': 'bu', '署': 'shu',
        '部': 'bu', '门': 'men', '用': 'yong', '户': 'hu',
        '密': 'mi', '码': 'ma', '加': 'jia', '解': 'jie',
        '学': 'xue', '习': 'xi', '工': 'gong', '作': 'zuo',
        '生': 'sheng', '活': 'huo', '时': 'shi', '间': 'jian',
        '年': 'nian', '月': 'yue', '日': 'ri', '点': 'dian',
        '分': 'fen', '秒': 'miao', '今': 'jin', '昨': 'zuo', '明': 'ming',
        '应': 'ying', '用': 'yong', '程': 'cheng', '序': 'xu',
        '数': 'shu', '字': 'zi', '画': 'hua', '像': 'xiang',
        '视': 'shi', '频': 'pin', '音': 'yin', '频': 'pin',
    }

    # 先处理中文 -> 拼音
    result = []
    for ch in text:
        if '\u4e00' <= ch <= '\u9fff':
            pinyin = pinyin_map.get(ch, '')
            if pinyin:
                result.append(pinyin)
            else:
                result.append('')
        else:
            result.append(ch)
    text = ''.join(result)

    # 特殊字符替换
    text = re.sub(r'[^\w\s-]', ' ', text)
    text = re.sub(r'[_\s]+', ' ', text).strip()

    if lowercase:
        text = text.lower()

    # 分隔符替换
    text = re.sub(r'\s+', separator, text)
    text = re.sub(r'-+', separator, text)

    # 截断
    if len(text) > max_length:
        text = text[:max_length]
        text = text.rstrip(separator)

    return text


# ============================================================
# 工具14: text_diff — 文本差异
# ============================================================
@mcp.tool()
def text_diff(
    text_a: str,
    text_b: str,
    output_format: str = 'unified',
    context_lines: int = 3,
    similarity: bool = True
) -> str:
    """比较两段文本的差异（Myers差分算法实现）。支持多种输出格式。

    Args:
        text_a: 原始文本
        text_b: 修改后文本
        output_format: unified / context / inline
        context_lines: 上下文行数（默认3）
        similarity: 是否显示相似度

    Returns:
        差异比较结果
    """
    lines_a = text_a.splitlines(keepends=True)
    lines_b = text_b.splitlines(keepends=True)

    # LCS + Myers 简化差分
    def _lcs_diff(a, b):
        """基于LCS的差分算法"""
        m, n = len(a), len(b)
        # 构建DP表
        dp = [[0] * (n + 1) for _ in range(m + 1)]
        for i in range(1, m + 1):
            for j in range(1, n + 1):
                if a[i - 1] == b[j - 1]:
                    dp[i][j] = dp[i - 1][j - 1] + 1
                else:
                    dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

        # 回溯
        ops = []
        i, j = m, n
        while i > 0 or j > 0:
            if i > 0 and j > 0 and a[i - 1] == b[j - 1]:
                ops.append(('keep', i - 1, j - 1))
                i -= 1
                j -= 1
            elif i > 0 and (j == 0 or dp[i - 1][j] >= dp[i][j - 1]):
                ops.append(('delete', i - 1, j - 1 if j > 0 else 0))
                i -= 1
            else:
                ops.append(('insert', i - 1 if i > 0 else 0, j - 1))
                j -= 1

        ops.reverse()
        return ops

    ops = _lcs_diff(lines_a, lines_b)

    # 计算相似度
    sim_score = None
    if similarity:
        # 用字符级别Jaccard相似度
        set_a = set(''.join(lines_a))
        set_b = set(''.join(lines_b))
        if set_a | set_b:
            sim_score = len(set_a & set_b) / len(set_a | set_b) * 100

    if output_format == 'inline':
        return _diff_inline(lines_a, lines_b, ops, sim_score)
    elif output_format == 'context':
        return _diff_context(lines_a, lines_b, ops, context_lines, sim_score)
    else:
        return _diff_unified(lines_a, lines_b, ops, context_lines, sim_score)


def _diff_unified(lines_a, lines_b, ops, context_lines, sim_score):
    """统一格式差异输出"""
    parts = [f"--- 原始文本 (共 {len(lines_a)} 行)",
             f"+++ 修改后文本 (共 {len(lines_b)} 行)"]

    if sim_score is not None:
        parts.append(f"--- 相似度: {sim_score:.1f}%")
    parts.append("")

    # 生成带行号的分组
    hunk = []
    last_line = -1
    for op in ops:
        typ, i, j = op
        line_num = i if typ == 'delete' else (j + len(lines_a))
        hunk.append((typ, i, j))

    # 简化：行级输出
    for i, (a_line, b_line) in enumerate(zip(lines_a, lines_b)):
        a_stripped = a_line.rstrip('\n\r')
        b_stripped = b_line.rstrip('\n\r')
        if a_stripped == b_stripped:
            parts.append(f' {a_stripped}')
        else:
            parts.append(f'-{a_stripped}')
            parts.append(f'+{b_stripped}')

    # 处理多余行
    if len(lines_a) > len(lines_b):
        for i in range(len(lines_b), len(lines_a)):
            parts.append(f'-{lines_a[i].rstrip()}')
    elif len(lines_b) > len(lines_a):
        for i in range(len(lines_a), len(lines_b)):
            parts.append(f'+{lines_b[i].rstrip()}')

    return '\n'.join(parts)


def _diff_context(lines_a, lines_b, ops, context_lines, sim_score):
    """上下文格式差异输出"""
    parts = [f"*** 原始文本 ***",
             f"--- 修改后文本 ---"]
    if sim_score is not None:
        parts.append(f"相似度: {sim_score:.1f}%")
    parts.append("")

    # 上下文格式：分组显示变化
    changes = set()
    for op in ops:
        typ, i, j = op
        if typ == 'delete':
            changes.add(('del', i))
        elif typ == 'insert':
            changes.add(('ins', j))

    # 简化输出
    for i, line in enumerate(lines_a):
        stripped = line.rstrip('\n\r')
        if ('del', i) in changes:
            parts.append(f'- {stripped}')
        else:
            parts.append(f'  {stripped}')

    if parts:
        parts.append('---')
    for j, line in enumerate(lines_b):
        stripped = line.rstrip('\n\r')
        if ('ins', j) in changes and (j >= len(lines_a) or lines_a[j].rstrip('\n\r') != stripped):
            parts.append(f'+ {stripped}')

    return '\n'.join(parts)


def _diff_inline(lines_a, lines_b, ops, sim_score):
    """行内高亮格式差异输出"""
    parts = []
    if sim_score is not None:
        parts.append(f"## 行内差异比较\n相似度: {sim_score:.1f}%\n")

    for i, (a_line, b_line) in enumerate(zip(lines_a, lines_b)):
        a_stripped = a_line.rstrip('\n\r')
        b_stripped = b_line.rstrip('\n\r')
        if a_stripped == b_stripped:
            parts.append(f'  {a_stripped}')
        else:
            # 字符级差异
            highlighted_a = _char_diff(a_stripped, b_stripped, side='left')
            highlighted_b = _char_diff(b_stripped, a_stripped, side='right')
            parts.append(f'- {highlighted_a}')
            parts.append(f'+ {highlighted_b}')

    if len(lines_a) > len(lines_b):
        for i in range(len(lines_b), len(lines_a)):
            parts.append(f'- {lines_a[i].rstrip()}')
    elif len(lines_b) > len(lines_a):
        for i in range(len(lines_a), len(lines_b)):
            parts.append(f'+ {lines_b[i].rstrip()}')

    return '\n'.join(parts)


def _char_diff(a, b, side='left'):
    """简单的字符级差异标记"""
    # LCS字符级
    m, n = len(a), len(b)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    # 回溯标记差异
    result = []
    i, j = m, n
    while i > 0 or j > 0:
        if i > 0 and j > 0 and a[i - 1] == b[j - 1]:
            result.append(a[i - 1])
            i -= 1
            j -= 1
        elif j > 0 and (i == 0 or dp[i][j - 1] >= dp[i - 1][j]):
            result.append(f'[+{b[j - 1]}]')
            j -= 1
        else:
            result.append(f'[-{a[i - 1]}]')
            i -= 1

    result.reverse()
    return ''.join(result)


# ============================================================
# 工具15: text_merger — 文本合并
# ============================================================
@mcp.tool()
def text_merger(
    base_text: str,
    text_a: str,
    text_b: str
) -> str:
    """三路合并（原版+A/B版本）。自动合并相同行，冲突部分标记。

    Args:
        base_text: 原始/基础版本
        text_a: 修改版本A
        text_b: 修改版本B

    Returns:
        合并结果，冲突部分以标准标记显示
    """
    base_lines = base_text.splitlines(keepends=True)
    a_lines = text_a.splitlines(keepends=True)
    b_lines = text_b.splitlines(keepends=True)

    # 对A和B分别做差分
    ops_a = _lcs_diffs(base_lines, a_lines)
    ops_b = _lcs_diffs(base_lines, b_lines)

    result = []
    i = j = 0

    while i < len(base_lines) or j < max(_last_line(ops_a), _last_line(ops_b)):
        # 检查这一行是否有冲突
        has_a = _has_change(ops_a, i)
        has_b = _has_change(ops_b, i)

        if not has_a and not has_b:
            # 双方都没改
            if i < len(base_lines):
                result.append(base_lines[i].rstrip('\n\r'))
            i += 1
        elif has_a and not has_b:
            # 只有A改了
            a_line = _get_change_line(ops_a, i, a_lines)
            if a_line is not None:
                result.append(a_line.rstrip('\n\r'))
            i += 1
        elif has_b and not has_a:
            # 只有B改了
            b_line = _get_change_line(ops_b, i, b_lines)
            if b_line is not None:
                result.append(b_line.rstrip('\n\r'))
            i += 1
        else:
            # 两边都改了 - 冲突
            a_line = _get_change_line(ops_a, i, a_lines)
            b_line = _get_change_line(ops_b, i, b_lines)
            a_text = a_line.rstrip('\n\r') if a_line else ''
            b_text = b_line.rstrip('\n\r') if b_line else ''

            if a_text == b_text:
                result.append(a_text)
            else:
                result.extend([
                    '<<<<<<< 版本A',
                    a_text,
                    '=======',
                    b_text,
                    '>>>>>>> 版本B',
                ])
            i += 1

    return '\n'.join(result)


def _lcs_diffs(base, modified):
    """返回修改行在base中的索引列表"""
    m, n = len(base), len(modified)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if base[i - 1] == modified[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    # 回溯找修改的行
    changed = set()
    i, j = m, n
    while i > 0 or j > 0:
        if i > 0 and j > 0 and base[i - 1] == modified[j - 1]:
            i -= 1
            j -= 1
        elif i > 0 and (j == 0 or dp[i - 1][j] >= dp[i][j - 1]):
            changed.add(i - 1)
            i -= 1
        else:
            j -= 1

    return changed


def _last_line(ops):
    """获取操作集合中的最大行号"""
    if not ops:
        return 0
    return max(ops)


def _has_change(ops, line_idx):
    """检查某行是否有修改"""
    return line_idx in ops


def _get_change_line(ops, base_idx, modified_lines):
    """获取修改后的行内容"""
    # 简化为直接返回修改行
    if base_idx < len(modified_lines):
        return modified_lines[base_idx]
    return None


# ============================================================
# 工具16: text_patcher — 文本修补（补丁验证）
# ============================================================
@mcp.tool()
def text_patcher(
    original: str,
    patch_text: str,
    reverse: bool = False
) -> str:
    """应用diff补丁或逆向补丁。验证补丁的可应用性。

    Args:
        original: 原始文本
        patch_text: 补丁文本（统一格式 diff）
        reverse: 是否逆向应用补丁

    Returns:
        补丁应用结果
    """
    # 解析统一格式补丁
    orig_lines = original.splitlines(keepends=True)

    # 解析 +/- 行
    patch_lines = patch_text.splitlines()
    additions = []
    deletions = []

    for line in patch_lines:
        if line.startswith('+') and not line.startswith('+++'):
            additions.append(line[1:])
        elif line.startswith('-') and not line.startswith('---'):
            deletions.append(line[1:])

    if not reverse:
        # 应用补丁：删除 → 添加
        result = []
        del_set = set(deletions)
        for line in orig_lines:
            stripped = line.rstrip('\n\r')
            if stripped in del_set and stripped in deletions:
                del_set.discard(stripped)
            else:
                result.append(line)

        # 在末尾添加
        for add in additions:
            result.append(add + '\n')

        return ''.join(result)
    else:
        # 逆向补丁：撤销添加，恢复删除
        result = []
        add_set = set(additions)
        for line in orig_lines:
            stripped = line.rstrip('\n\r')
            if stripped in add_set:
                add_set.discard(stripped)
                continue
            result.append(line)

        for deletion in deletions:
            result.append(deletion + '\n')

        return ''.join(result)


# ============================================================
# 工具17: code_syntax_highlighter — 代码语法高亮（ANSI转义码）
# ============================================================
@mcp.tool()
def code_syntax_highlighter(
    code: str,
    language: str = 'python',
    show_line_numbers: bool = True
) -> str:
    """代码语法高亮（使用ANSI转义序列）。支持Python/JavaScript/HTML/CSS/Java/C++/SQL/JSON。

    Args:
        code: 源代码文本
        language: 语言 - python / javascript / html / css / java / cpp / sql / json
        show_line_numbers: 是否显示行号

    Returns:
        带ANSI高亮的代码（在终端中显示颜色）
    """
    # 关键字和模式定义
    keywords = {
        'python': [
            r'\b(?:def|class|if|elif|else|for|while|return|import|from|as|try|except|finally|with|pass|break|continue|and|or|not|in|is|None|True|False|raise|yield|lambda|global|nonlocal|del|assert|async|await|print|range|len|int|str|float|list|dict|set|tuple|type|super|self|__init__|__str__)\b'
        ],
        'javascript': [
            r'\b(?:function|var|let|const|if|else|for|while|do|switch|case|break|continue|return|new|this|class|extends|import|export|default|from|async|await|try|catch|finally|throw|typeof|instanceof|of|in|undefined|null|true|false|Promise|console|require|module)\b'
        ],
        'html': [
            r'</?[a-zA-Z][^>]*>',
            r'&[a-zA-Z]+;',
            r'"[^"]*"'
        ],
        'css': [
            r'\{|\}',
            r'[a-zA-Z-]+(?=\s*:)',
            r'#[0-9a-fA-F]{3,8}\b',
            r'[.\d]+(?:px|em|rem|%|vh|vw|pt)?',
        ],
        'java': [
            r'\b(?:public|private|protected|class|interface|extends|implements|static|final|void|int|long|double|float|boolean|String|if|else|for|while|do|switch|case|break|continue|return|new|try|catch|finally|throw|throws|import|package|abstract|synchronized|volatile|transient|super|this|null|true|false)\b'
        ],
        'cpp': [
            r'\b(?:int|long|double|float|char|bool|void|auto|const|static|class|struct|enum|union|namespace|using|template|typename|public|private|protected|virtual|override|if|else|for|while|do|switch|case|break|continue|return|new|delete|try|catch|throw|include|define|typedef|sizeof|true|false|nullptr|null)\b'
        ],
        'sql': [
            r'\b(?:SELECT|FROM|WHERE|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|TABLE|ALTER|DROP|INDEX|VIEW|JOIN|LEFT|RIGHT|INNER|OUTER|ON|AND|OR|NOT|IN|LIKE|BETWEEN|IS|NULL|AS|ORDER|BY|GROUP|HAVING|LIMIT|OFFSET|UNION|ALL|DISTINCT|COUNT|SUM|AVG|MAX|MIN|EXISTS|CASE|WHEN|THEN|ELSE|END|PRIMARY|KEY|FOREIGN|REFERENCES|CASCADE|DEFAULT|IF|INT|VARCHAR|TEXT|BOOLEAN|DATE|FLOAT|DOUBLE|DECIMAL|TRUE|FALSE)\b'
        ],
        'json': [
            r'"[^"]*"\s*:',
            r':\s*"[^"]*"',
            r'\b(?:true|false|null)\b',
            r'\b-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b',
        ],
    }

    # ANSI颜色
    _RESET = '\033[0m'
    _KEYWORD = '\033[1;34m'    # 蓝色粗体 - 关键字
    _STRING = '\033[0;32m'     # 绿色 - 字符串
    _COMMENT = '\033[0;90m'    # 灰色 - 注释
    _NUMBER = '\033[0;35m'     # 紫色 - 数字
    _TYPE = '\033[1;33m'       # 黄色 - 类型

    lines = code.split('\n')
    result_lines = []

    for lineno, line in enumerate(lines, 1):
        highlighted = line
        if language == 'python':
            # 注释
            highlighted = re.sub(r'(#.*)', rf'{_COMMENT}\1{_RESET}', highlighted)
        elif language in ('javascript', 'java', 'cpp'):
            highlighted = re.sub(r'(//.*)', rf'{_COMMENT}\1{_RESET}', highlighted)

        # 字符串 (简单双引号)
        highlighted = re.sub(r'("[^"]*")', rf'{_STRING}\1{_RESET}', highlighted)
        highlighted = re.sub(r"('[^']*')", rf'{_STRING}\1{_RESET}', highlighted)

        # 关键字
        lang_keywords = keywords.get(language, [])
        for kw_pat in lang_keywords:
            highlighted = re.sub(kw_pat, rf'{_KEYWORD}\g<0>{_RESET}', highlighted)

        # 数字
        highlighted = re.sub(r'\b(\d+)\b', rf'{_NUMBER}\1{_RESET}', highlighted)

        line_num = f'{lineno:>4} ' if show_line_numbers else ''
        result_lines.append(f'{line_num}{highlighted}')

    return '\n'.join(result_lines)


# ============================================================
# 工具18: text_wrapper — 文本换行
# ============================================================
@mcp.tool()
def text_wrapper(
    text: str,
    width: int = 80,
    break_long_words: bool = True,
    indent_level: int = 0,
    indent_string: str = '    '
) -> str:
    """智能文本换行。支持单词边界/CJK边界换行、段落感知、缩进控制。

    Args:
        text: 要换行的文本
        width: 每行最大宽度（默认80）
        break_long_words: 是否打断长单词（默认True）
        indent_level: 缩进层级（默认0）
        indent_string: 缩进字符串（默认4个空格）

    Returns:
        换行后的文本
    """
    paragraphs = re.split(r'\n\s*\n', text.strip())
    result = []
    prefix = indent_string * indent_level
    available_width = width - len(prefix)

    if available_width < 10:
        available_width = 10

    for para in paragraphs:
        para = para.replace('\n', ' ')
        para = re.sub(r'\s+', ' ', para).strip()
        if not para:
            continue

        wrapped = _wrap_paragraph(para, available_width, break_long_words)
        for line in wrapped:
            result.append(prefix + line)
        result.append('')

    return '\n'.join(result)


def _wrap_paragraph(text: str, width: int, break_long: bool) -> list:
    """对单个段落执行智能换行"""
    lines = []
    while len(text) > width:
        # 尝试在宽度内找到断点
        break_at = width
        # 从后往前找空格/CJK边界
        for i in range(width, width // 2, -1):
            if i < len(text):
                ch = text[i]
                if ch == ' ' or ('\u4e00' <= ch <= '\u9fff') or ch in '.,;:!?，。；：！？、':
                    break_at = i + 1 if ch == ' ' else i
                    break

        if break_at == width:
            # 没找到合适断点
            if break_long:
                lines.append(text[:width])
                text = text[width:]
            else:
                # 找下一个空格
                next_space = text.find(' ', width)
                if next_space == -1:
                    lines.append(text)
                    text = ''
                else:
                    lines.append(text[:next_space])
                    text = text[next_space + 1:]
        else:
            lines.append(text[:break_at].rstrip())
            text = text[break_at:].lstrip()

    if text:
        lines.append(text)

    return lines


# ============================================================
# 工具19: table_formatter — 表格格式化
# ============================================================
@mcp.tool()
def table_formatter(
    data: str,
    input_format: str = 'markdown',
    output_format: str = 'box',
    align: str = 'left'
) -> str:
    """表格格式化。支持Markdown/对齐文本/框线格式(ASCII Box Drawing)。

    Args:
        data: 表格数据
        input_format: 输入格式 - markdown / tsv / aligned
        output_format: 输出格式 - markdown / aligned / box
        align: 列对齐 - left / right / center

    Returns:
        格式化后的表格
    """
    rows = []

    if input_format == 'tsv':
        for line in data.strip().split('\n'):
            line = line.strip()
            if line:
                cells = [c.strip() for c in line.split('\t')]
                rows.append(cells)
    elif input_format == 'aligned':
        for line in data.strip().split('\n'):
            line = line.rstrip()
            if line.strip():
                cells = re.split(r'\s{2,}', line.strip())
                rows.append(cells)
    else:
        # markdown
        for line in data.strip().split('\n'):
            line = line.strip()
            if not line or line.startswith('|---'):
                continue
            line = line.strip('|')
            cells = [c.strip() for c in line.split('|')]
            rows.append(cells)

    if not rows:
        return "**错误**: 未能解析出表格数据"

    max_cols = max(len(r) for r in rows)
    # 统一列数
    for r in rows:
        while len(r) < max_cols:
            r.append('')

    # 计算列宽
    col_widths = [0] * max_cols
    for row in rows:
        for i, cell in enumerate(row):
            # 中文字符算2个宽度
            visual_len = sum(2 if '\u4e00' <= c <= '\u9fff' else 1 for c in cell)
            col_widths[i] = max(col_widths[i], visual_len)

    def _pad(text: str, width: int, align_mode: str) -> str:
        """填充文本到指定宽度，考虑中文字符"""
        visual_len = sum(2 if '\u4e00' <= c <= '\u9fff' else 1 for c in text)
        padding = width - visual_len
        if padding <= 0:
            return text
        if align_mode == 'right':
            return ' ' * padding + text
        elif align_mode == 'center':
            left = padding // 2
            right = padding - left
            return ' ' * left + text + ' ' * right
        else:
            return text + ' ' * padding

    if output_format == 'box':
        result = []
        # 顶框
        top = '┌' + '┬'.join('─' * w for w in col_widths) + '┐'
        result.append(top)
        for idx, row in enumerate(rows):
            line = '│' + '│'.join(_pad(c, col_widths[i], align) for i, c in enumerate(row)) + '│'
            result.append(line)
            if idx == 0:
                mid = '├' + '┼'.join('─' * w for w in col_widths) + '┤'
                result.append(mid)
        # 底框
        bottom = '└' + '┴'.join('─' * w for w in col_widths) + '┘'
        result.append(bottom)
        return '\n'.join(result)

    elif output_format == 'aligned':
        result = []
        for idx, row in enumerate(rows):
            line = '  '.join(_pad(c, col_widths[i], align) for i, c in enumerate(row))
            result.append(line)
            if idx == 0:
                sep = '  '.join('─' * w for w in col_widths)
                result.append(sep)
        return '\n'.join(result)

    else:
        # markdown
        result = []
        result.append('| ' + ' | '.join(rows[0]) + ' |')
        if align == 'center':
            sep = '| ' + ' | '.join(':---:' for _ in rows[0]) + ' |'
        elif align == 'right':
            sep = '| ' + ' | '.join('---:' for _ in rows[0]) + ' |'
        else:
            sep = '| ' + ' | '.join('---' for _ in rows[0]) + ' |'
        result.append(sep)
        for row in rows[1:]:
            result.append('| ' + ' | '.join(row) + ' |')
        return '\n'.join(result)


# ============================================================
# 工具20: case_converter — 大小写转换
# ============================================================
@mcp.tool()
def case_converter(
    text: str,
    target_case: str = 'snake_case'
) -> str:
    """字符串大小写格式转换。支持多种命名规范。

    Args:
        text: 要转换的字符串
        target_case: 目标格式 - camelCase / PascalCase / snake_case / kebab-case / UPPER_CASE / title case / Sentence case

    Returns:
        转换后的字符串
    """
    # 先分词
    words = _tokenize_words(text)
    if not words:
        return ''

    def _lower_first(s: str) -> str:
        return s[0].lower() + s[1:] if s else ''

    def _upper_first(s: str) -> str:
        return s[0].upper() + s[1:] if s else ''

    result = ''
    if target_case == 'camelCase':
        result = words[0].lower() + ''.join(w.capitalize() for w in words[1:])
    elif target_case == 'PascalCase':
        result = ''.join(w.capitalize() for w in words)
    elif target_case == 'snake_case':
        result = '_'.join(w.lower() for w in words)
    elif target_case == 'kebab-case':
        result = '-'.join(w.lower() for w in words)
    elif target_case == 'UPPER_CASE':
        result = '_'.join(w.upper() for w in words)
    elif target_case == 'title case':
        result = ' '.join(w.capitalize() for w in words)
    elif target_case == 'Sentence case':
        if words:
            result = words[0].capitalize() + ' ' + ' '.join(w.lower() for w in words[1:])
        else:
            result = ''
    else:
        return f"**错误**: 不支持的目标格式 '{target_case}'"

    return result


def _tokenize_words(text: str) -> list:
    """将各种命名规范的字符串拆分为单词列表"""
    # 先处理各种分隔符
    text = text.replace('-', ' ').replace('_', ' ').replace('.', ' ')
    # 在大小写边界插入空格 (camelCase -> camel Case)
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    text = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', text)
    words = text.split()
    words = [w.strip(' ,.;:!?()[]{}"\'').lower() for w in words if w.strip()]
    return words


# ============================================================
# 工具21: encoding_detector — 编码检测
# ============================================================
@mcp.tool()
def encoding_detector(
    data_hex: str,
    max_bytes: int = 1024
) -> str:
    """检测文本数据的编码格式。支持UTF-8/UTF-16/GBK等启发式检测。

    Args:
        data_hex: 数据的十六进制表示
        max_bytes: 最大检测字节数

    Returns:
        编码检测结果和分析
    """
    try:
        raw_bytes = bytes.fromhex(data_hex.replace(' ', '').replace('\n', ''))
    except ValueError as e:
        return f"**错误**: 无效的十六进制数据 - {e}"

    raw_bytes = raw_bytes[:max_bytes]
    total_bytes = len(raw_bytes)
    results = []

    # BOM 检测
    bom_info = _detect_bom(raw_bytes)
    if bom_info:
        results.append(f"**BOM检测**: 检测到 {bom_info}")
    else:
        results.append("**BOM检测**: 未检测到BOM")

    # UTF-8 检测
    utf8_valid, utf8_info = _check_utf8(raw_bytes)
    results.append(f"\n### UTF-8\n**有效性**: {'有效' if utf8_valid else '无效'}")
    results.append(f"**详情**: {utf8_info}")

    # UTF-16 检测
    utf16_le_valid, utf16_be_valid, utf16_info = _check_utf16(raw_bytes)
    results.append(f"\n### UTF-16 LE\n**有效性**: {'可能有效' if utf16_le_valid else '无效'}")
    results.append(f"### UTF-16 BE\n**有效性**: {'可能有效' if utf16_be_valid else '无效'}")
    results.append(f"**详情**: {utf16_info}")

    # GBK/Shift-JIS 启发式检测
    gbk_score = _score_gbk(raw_bytes)
    sjis_score = _score_shift_jis(raw_bytes)
    results.append(f"\n### GBK\n**匹配分数**: {gbk_score:.1f}%")
    results.append(f"### Shift-JIS\n**匹配分数**: {sjis_score:.1f}%")

    # ISO-8859 检测
    ascii_pct = sum(1 for b in raw_bytes if 32 <= b <= 126 or b in (9, 10, 13)) / total_bytes * 100
    results.append(f"\n### ASCII/ISO-8859\n**ASCII字符占比**: {ascii_pct:.1f}%")
    if ascii_pct > 95:
        results.append("**结论**: 很可能是纯ASCII/ISO-8859文本")
    elif utf8_valid:
        results.append("**结论**: 很可能是UTF-8编码")
    elif utf16_le_valid:
        results.append("**结论**: 很可能是UTF-16 LE编码")
    elif utf16_be_valid:
        results.append("**结论**: 很可能是UTF-16 BE编码")

    return '\n'.join(results)


def _detect_bom(data: bytes) -> str:
    """检测BOM"""
    if data[:4] == b'\xff\xfe\x00\x00':
        return 'UTF-32 LE'
    if data[:4] == b'\x00\x00\xfe\xff':
        return 'UTF-32 BE'
    if data[:3] == b'\xef\xbb\xbf':
        return 'UTF-8'
    if data[:2] == b'\xff\xfe':
        return 'UTF-16 LE'
    if data[:2] == b'\xfe\xff':
        return 'UTF-16 BE'
    return ''


def _check_utf8(data: bytes) -> tuple:
    """检查是否为有效UTF-8"""
    i = 0
    valid_seq = 0
    invalid_seq = 0
    while i < len(data):
        b = data[i]
        if b & 0x80 == 0:
            valid_seq += 1
            i += 1
        elif b & 0xe0 == 0xc0:
            if i + 1 < len(data) and data[i+1] & 0xc0 == 0x80:
                valid_seq += 1
                i += 2
            else:
                invalid_seq += 1
                i += 1
        elif b & 0xf0 == 0xe0:
            if (i + 2 < len(data) and data[i+1] & 0xc0 == 0x80
                    and data[i+2] & 0xc0 == 0x80):
                valid_seq += 1
                i += 3
            else:
                invalid_seq += 1
                i += 1
        elif b & 0xf8 == 0xf0:
            if (i + 3 < len(data) and data[i+1] & 0xc0 == 0x80
                    and data[i+2] & 0xc0 == 0x80
                    and data[i+3] & 0xc0 == 0x80):
                valid_seq += 1
                i += 4
            else:
                invalid_seq += 1
                i += 1
        else:
            invalid_seq += 1
            i += 1

    total = valid_seq + invalid_seq
    if total == 0:
        return True, '空数据'
    return invalid_seq == 0, f'有效序列: {valid_seq}, 无效序列: {invalid_seq}'


def _check_utf16(data: bytes) -> tuple:
    """检查是否为有效UTF-16"""
    if len(data) < 2:
        return False, False, '数据过短'

    # 尝试 LE
    le_valid = 0
    le_invalid = 0
    for i in range(0, len(data) - 1, 2):
        high = data[i]
        low = data[i+1]
        code_point = high | (low << 8)
        if 0xd800 <= code_point <= 0xdbff:
            if i + 3 < len(data):
                le_valid += 1
            else:
                le_invalid += 1
        elif 0xdc00 <= code_point <= 0xdfff:
            le_invalid += 1
        else:
            le_valid += 1

    # 尝试 BE
    be_valid = 0
    be_invalid = 0
    for i in range(0, len(data) - 1, 2):
        high = data[i+1]
        low = data[i]
        code_point = (high << 8) | low
        if 0xd800 <= code_point <= 0xdbff:
            if i + 3 < len(data):
                be_valid += 1
            else:
                be_invalid += 1
        elif 0xdc00 <= code_point <= 0xdfff:
            be_invalid += 1
        else:
            be_valid += 1

    le_total = le_valid + le_invalid
    be_total = be_valid + be_invalid
    le_ok = le_invalid == 0 and le_total > 0
    be_ok = be_invalid == 0 and be_total > 0
    return le_ok, be_ok, f'LE有效/总数: {le_valid}/{le_total}, BE有效/总数: {be_valid}/{be_total}'


def _score_gbk(data: bytes) -> float:
    """GBK编码启发式分数"""
    score = 0
    total = 0
    i = 0
    while i < len(data):
        b = data[i]
        if b < 0x80:
            score += 1
            total += 1
            i += 1
        elif 0x81 <= b <= 0xfe and i + 1 < len(data):
            b2 = data[i+1]
            if 0x40 <= b2 <= 0xfe and b2 != 0x7f:
                score += 1
                total += 1
                i += 2
            else:
                total += 1
                i += 1
        else:
            total += 1
            i += 1
    return (score / total * 100) if total > 0 else 0


def _score_shift_jis(data: bytes) -> float:
    """Shift-JIS编码启发式分数"""
    score = 0
    total = 0
    i = 0
    while i < len(data):
        b = data[i]
        if b < 0x80 or (0xa1 <= b <= 0xdf):
            score += 1
            total += 1
            i += 1
        elif 0x81 <= b <= 0x9f and i + 1 < len(data):
            b2 = data[i+1]
            if 0x40 <= b2 <= 0xfc and b2 != 0x7f:
                score += 1
                total += 1
                i += 2
            else:
                total += 1
                i += 1
        elif 0xe0 <= b <= 0xef and i + 1 < len(data):
            b2 = data[i+1]
            if 0x40 <= b2 <= 0xfc and b2 != 0x7f:
                score += 1
                total += 1
                i += 2
            else:
                total += 1
                i += 1
        else:
            total += 1
            i += 1
    return (score / total * 100) if total > 0 else 0


# ============================================================
# 工具22: byte_analyzer — 字节分析
# ============================================================
@mcp.tool()
def byte_analyzer(
    data_hex: str,
    bytes_per_line: int = 16,
    show_ascii: bool = True,
    show_frequency: bool = True,
    show_entropy: bool = True
) -> str:
    """字节分析工具：十六进制转储、ASCII视图、频率分析、熵值计算。

    Args:
        data_hex: 数据的十六进制表示
        bytes_per_line: 每行显示的字节数（默认16）
        show_ascii: 是否显示ASCII视图
        show_frequency: 是否显示频率分析
        show_entropy: 是否显示熵值

    Returns:
        字节分析结果
    """
    try:
        raw_bytes = bytes.fromhex(data_hex.replace(' ', '').replace('\n', ''))
    except ValueError as e:
        return f"**错误**: 无效的十六进制数据 - {e}"

    total = len(raw_bytes)
    parts = [f"## 字节分析结果", f"**总字节数**: {total}", ""]

    # 十六进制转储
    parts.append("### 十六进制转储")
    parts.append("```")
    addr_width = max(4, (total.bit_length() + 3) // 4)
    for offset in range(0, total, bytes_per_line):
        chunk = raw_bytes[offset:offset + bytes_per_line]
        hex_str = ' '.join(f'{b:02x}' for b in chunk)
        hex_str = hex_str.ljust(bytes_per_line * 3 - 1)
        addr = f'{offset:0{addr_width}x}'
        if show_ascii:
            ascii_str = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in chunk)
            parts.append(f'{addr}  {hex_str}  |{ascii_str}|')
        else:
            parts.append(f'{addr}  {hex_str}')
    parts.append("```")

    # 字节频率
    if show_frequency:
        counter = Counter(raw_bytes)
        most_common = counter.most_common(16)
        parts.append("\n### 字节频率 (Top 16)")
        parts.append("| 字节 | 十六进制 | 字符 | 次数 | 频率 | 柱状图 |")
        parts.append("|------|----------|------|------|------|--------|")
        max_count = most_common[0][1] if most_common else 1
        for b_val, count in most_common:
            pct = count / total * 100
            bar_len = int(count / max_count * 20)
            bar = '█' * bar_len
            ch = chr(b_val) if 32 <= b_val <= 126 else '.'
            parts.append(f"| {b_val:3d} | 0x{b_val:02x} | {ch} | {count} | {pct:.2f}% | {bar} |")

    # 熵值
    if show_entropy:
        entropy = 0.0
        for b_val in range(256):
            p = counter.get(b_val, 0) / total if total > 0 else 0
            if p > 0:
                entropy -= p * math.log2(p)
        parts.append(f"\n### 熵值分析")
        parts.append(f"**香农熵**: {entropy:.4f} bits/byte")
        parts.append(f"**最大可能熵**: 8 bits/byte")
        parts.append(f"**相对熵**: {entropy / 8 * 100:.1f}%")
        if entropy < 4:
            parts.append("**判定**: 低熵数据 (可能有重复模式或非随机)")
        elif entropy < 7:
            parts.append("**判定**: 中等熵数据")
        else:
            parts.append("**判定**: 高熵数据 (接近随机/加密数据)")

        # 重复模式检测
        if total >= 4:
            # 查找重复的4字节序列
            seen = {}
            repeats = []
            for i in range(total - 3):
                seq = raw_bytes[i:i+4]
                if seq in seen:
                    repeats.append((seen[seq], i, seq))
                else:
                    seen[seq] = i
            if repeats:
                parts.append(f"\n**检测到重复模式**: {len(repeats)} 处")
                parts.append("| 偏移1 | 偏移2 | 4字节序列 |")
                parts.append("|-------|-------|----------|")
                for r in repeats[:10]:
                    seq_hex = ' '.join(f'{b:02x}' for b in r[2])
                    parts.append(f"| 0x{r[0]:x} | 0x{r[1]:x} | {seq_hex} |")
                if len(repeats) > 10:
                    parts.append(f"*...及其他 {len(repeats) - 10} 处*")
            else:
                parts.append("\n**未检测到明显的4字节重复模式**")

    # ASCII表
    parts.append("\n### ASCII对照表 (可打印字符)")
    parts.append("| 十进制 | 十六进制 | 字符 |")
    parts.append("|--------|----------|------|")
    for b_val in range(32, 127):
        parts.append(f"| {b_val:3d} | 0x{b_val:02x} | {chr(b_val)} |")

    return '\n'.join(parts)


# ============================================================
# 入口
# ============================================================
if __name__ == '__main__':
    mcp.run()