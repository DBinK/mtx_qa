import json
from collections import defaultdict
from pathlib import Path

def generate_html_compare_highlight(file_mapping: dict[str, str | Path], output_html_path: str | Path) -> None:
    """
    读取多组不同结构的 JSON 列表，通过 name 字段对齐，并生成一个带有 JSON 语法高亮的 HTML 对比页面。
    """
    output_path = Path(output_html_path)
    aligned_data = defaultdict(dict)
    all_names = set()
    
    # 读取所有文件并按 name 聚合
    for key, file_path in file_mapping.items():
        p = Path(file_path)
        if not p.exists():
            print(f"警告: 文件不存在 -> {p}")
            continue
            
        with p.open("r", encoding="utf-8") as f:
            try:
                data_list = json.load(f)
                for item in data_list:
                    name = item.get("name")
                    if name:
                        all_names.add(name)
                        item_copy = dict(item)
                        item_copy.pop("name", None)
                        aligned_data[name][key] = item_copy
            except Exception as e:
                print(f"解析文件失败 {p}: {e}")

    sorted_names = sorted(list(all_names))
    file_keys = list(file_mapping.keys())
    
    # 构建带有 Prism.js 语法高亮的 HTML 模版
    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>JSON 组别多维度全量内容对比 (含高亮)</title>
    <!-- 引入 Prism.js 默认暗黑主题 CSS -->
    <link href="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/themes/prism-tomorrow.min.css" rel="stylesheet" />
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: #f8f9fa;
            margin: 0;
            padding: 20px;
            color: #333;
        }}
        .header {{
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #dee2e6;
        }}
        .header h1 {{
            margin: 0 0 8px 0;
            font-size: 24px;
            color: #212529;
        }}
        .header p {{
            margin: 0;
            color: #6c757d;
            font-size: 14px;
        }}
        .table-container {{
            max-width: 100%;
            overflow-x: auto;
            background-color: #fff;
            border-radius: 8px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.05);
            border: 1px solid #dee2e6;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
        }}
        th, td {{
            padding: 12px 16px;
            text-align: left;
            vertical-align: top;
            border-bottom: 1px solid #dee2e6;
            border-right: 1px solid #dee2e6;
        }}
        th {{
            background-color: #f1f3f5;
            font-weight: 600;
            color: #495057;
            position: sticky;
            top: 0;
            z-index: 10;
        }}
        /* 冻结视频名称列 */
        th:first-child, td:first-child {{
            position: sticky;
            left: 0;
            width: 180px;
            min-width: 180px;
            background-color: #f8f9fa;
            font-weight: bold;
            z-index: 5;
            border-right: 2px solid #ced4da;
        }}
        th:first-child {{
            z-index: 15;
            background-color: #e9ecef;
        }}
        tr:hover td:first-child {{
            background-color: #e9ecef;
        }}
        tr:hover {{
            background-color: #fdfdfd;
        }}
        /* 对比列宽 */
        th.compare-col, td.compare-col {{
            width: 450px;
            min-width: 400px;
        }}
        /* 重写 Prism.js 的默认边距与字体样式，使其适应表格单元格 */
        pre[class*="language-"] {{
            margin: 0 !important;
            padding: 10px !important;
            border-radius: 4px !important;
            font-size: 12px !important;
            max-height: 400px; /* 限制单个单元格最大高度，防止某一项 actions 太多拉得太长 */
            overflow-y: auto;
            white-space: pre-wrap !important; /* 强制换行 */
            word-break: break-all !important;
        }}
        code[class*="language-"] {{
            font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, Courier, monospace !important;
        }}
        .empty-block {{
            color: #adb5bd;
            font-style: italic;
            text-align: center;
            padding: 20px 0;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 8px;
            font-size: 11px;
            font-weight: 600;
            color: #fff;
            background-color: #0d6efd;
            border-radius: 4px;
            margin-bottom: 6px;
        }}
        .badge.nodesc {{ background-color: #6c757d; }}
        .badge.desc {{ background-color: #198754; }}
        .badge.bottle {{ background-color: #0dcaf0; color: #333; }}
    </style>
</head>
<body>

<div class="header">
    <h1>JSON 组别多维度全量内容对比</h1>
    <p>基于 <strong>name</strong> 字段自动对齐，并排展示各个组别文件的全量异构内容（支持高亮与单元格内滚动）。</p>
</div>

<div class="table-container">
    <table>
        <thead>
            <tr>
                <th>视频名称 (name)</th>
    """
    
    for key in file_keys:
        html_content += f'<th class="compare-col">组别: {key}<br><span style="font-size:11px;font-weight:normal;color:#6c757d;">{file_mapping[key]}</span></th>\n'
        
    html_content += """            </tr>
        </thead>
        <tbody>
    """
    
    for name in sorted_names:
        html_content += f"            <tr>\n"
        html_content += f"                <td><span style='color:#0d6efd;'>{name}</span></td>\n"
        
        for key in file_keys:
            html_content += f'                <td class="compare-col">\n'
            item_data = aligned_data[name].get(key)
            
            if item_data is not None:
                pretty_json = json.dumps(item_data, ensure_ascii=False, indent=4)
                html_content += f'                    <div class="badge {key}">{key}</div>\n'
                # 关键：加上 class="language-json" 触发高亮
                html_content += f'                    <pre class="language-json"><code class="language-json">{pretty_json}</code></pre>\n'
            else:
                html_content += f'                    <div class="empty-block">该文件未包含此条目</div>\n'
                
            html_content += f"                </td>\n"
        html_content += f"            </tr>\n"
        
    html_content += """        </tbody>
    </table>
</div>

    <!-- 引入 Prism.js 核心脚本与 JSON 组件 -->
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-core.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/plugins/autoloader/prism-autoloader.min.js"></script>
</body>
</html>
"""

    output_path.write_text(html_content, encoding="utf-8")
    print(f"带高亮的对比 HTML 已生成: {output_path.resolve()}")

if __name__ == "__main__":
    input_files = {
        'nodesc': 'tmp/action/n78_nodesc.json',
        'desc': 'tmp/action/n78.json',
        'bottle': 'tmp/action/n78_bottle.json'
    }
    output_html = "tmp/action/compare_result.html"
    generate_html_compare_highlight(input_files, output_html)