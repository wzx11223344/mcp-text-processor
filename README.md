# MCP文本处理服务器 (Text Processor MCP Server)

纯Python标准库实现的MCP (Model Context Protocol) 文本处理服务器，提供22个文本处理工具。

## 功能概览

### 格式转换工具
| 工具 | 说明 |
|------|------|
| `markdown_to_html` | Markdown → HTML 转换器（支持标题/列表/粗斜体/代码/链接/图片/表格/引用块） |
| `html_to_text` | HTML → 纯文本（标签剥离 + 实体解码 + 空白规范化） |
| `json_formatter` | JSON 格式化（解析验证 + 格式化输出 + 压缩模式 + 排序键） |
| `csv_processor` | CSV 处理（解析 + 验证 + 格式转换：Markdown表格/HTML/JSON/对齐文本） |
| `xml_to_dict` | XML 解析（栈式解析器 → Python字典 → JSON输出） |

### 编码与安全工具
| 工具 | 说明 |
|------|------|
| `base64_codec` | Base64 编解码（标准/URL安全/MIME三种模式） |
| `hash_calculator` | 哈希计算（MD5/SHA1/SHA256/SHA512/CRC32，支持文本和文件） |
| `simple_encrypt` | 简单加密（凯撒/Vigenère/XOR密码 + 频率分析破译提示） |
| `text_compressor` | 文本压缩（游程编码RLE + LZ77简化 + 霍夫曼编码建树+变长码） |

### 正则与模式工具
| 工具 | 说明 |
|------|------|
| `regex_tester` | 正则测试器（匹配结果 + 捕获组 + 命名组 + 替换预览 + flags测试） |
| `regex_builder` | 正则构建器（从常见模式组合：邮箱/URL/电话/日期/IP/数字等） |
| `pattern_extractor` | 模式提取（批量正则提取 + 去重 + 排序 + 计数） |
| `slug_generator` | Slug 生成（中文拼音映射 + 拉丁化 + 特殊字符替换 + 截断） |

### 差异与合并工具
| 工具 | 说明 |
|------|------|
| `text_diff` | 文本差异（Myers差分算法/LCS + 统一格式/上下文格式/行内高亮 + 相似度） |
| `text_merger` | 文本合并（三路合并：原版+A/B + 冲突标记 + 自动合并相同行） |
| `text_patcher` | 文本修补（应用diff补丁 + 逆向补丁 + 补丁验证） |

### 格式美化工具
| 工具 | 说明 |
|------|------|
| `code_syntax_highlighter` | 代码语法高亮（Python/JS/HTML/CSS/Java/C++/SQL/JSON + ANSI着色 + 行号） |
| `text_wrapper` | 文本换行（按单词/CJK边界智能换行 + 段落感知 + 缩进控制） |
| `table_formatter` | 表格格式化（Markdown/对齐文本/ASCII Box Drawing + 列对齐） |
| `case_converter` | 大小写转换（camelCase/PascalCase/snake_case/kebab-case/UPPER_CASE 等） |

### 分析工具
| 工具 | 说明 |
|------|------|
| `encoding_detector` | 编码检测（BOM检测 + UTF-8/UTF-16/GBK/Shift-JIS/ISO-8859启发式检测） |
| `byte_analyzer` | 字节分析（十六进制转储 + ASCII视图 + 字节频率 + 熵值 + 重复模式） |

## 安装与运行

```bash
# 安装依赖
pip install mcp

# 运行服务器
python main.py
```

## 依赖

- 纯 Python 标准库
- 仅需 `mcp` 包用于 MCP 协议支持

## 与 AI 客户端集成

在 MCP 客户端配置中添加：

```json
{
  "mcpServers": {
    "text-processor": {
      "command": "python",
      "args": ["/path/to/main.py"]
    }
  }
}
```

## 技术特性

- 纯正则实现 Markdown 解析（无需第三方 Markdown 库）
- 基于 LCS 的 Myers 差分算法
- 三路合并（Three-way merge）算法
- 霍夫曼编码完整建树 + 变长码生成
- 字节级别 UTF-8/UTF-16 验证 + GBK/Shift-JIS 启发式评分
- 香农熵计算 + 字节频率柱状图
- 中文拼音映射 Slug 生成
- Stack-based XML 解析器
