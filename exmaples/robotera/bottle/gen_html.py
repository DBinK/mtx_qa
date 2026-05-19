import json
from collections import defaultdict
from pathlib import Path

def generate_html_virtual_scroll_fix(file_mapping: dict[str, str | Path], output_html_path: str | Path) -> None:
    """
    读取多组不同结构的 JSON 列表，通过 name 字段对齐。
    引入全屏状态拦截机制，彻底修复虚拟滚动导致视频无法全屏的原生 Bug。
    """
    output_path = Path(output_html_path)
    aligned_data = defaultdict(dict)
    all_names = set()
    
    # 1. 解析并聚合数据
    for key, file_path in file_mapping.items():
        p = Path(file_path)
        if not p.exists():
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
    first_key = file_keys[0]
    
    # 2. 构造前端纯静态数据集
    frontend_rows = []
    for name in sorted_names:
        relative_video_path = f"videos/{name}"
        row_data = {
            "name": name,
            "video_path": relative_video_path,
            "columns": {}
        }
        
        for key in file_keys:
            item_data = aligned_data[name].get(key)
            if item_data is not None:
                row_data["columns"][key] = json.dumps(item_data, ensure_ascii=False, indent=4)
            else:
                row_data["columns"][key] = None
                
        frontend_rows.append(row_data)

    # 3. 动态渲染表头
    th_elements = "".join([f'                <th class="col-compare">组别: {key}</th>\n' for key in file_keys])

    html_header_part = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>JSON 组别多维度对比 (全屏修复高性能版)</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/themes/prism-tomorrow.min.css" rel="stylesheet" />
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background-color: #f8f9fa;
            margin: 0;
            padding: 20px;
            color: #333;
            overflow: hidden;
        }}
        .header {{
            height: 60px;
            margin-bottom: 15px;
            border-bottom: 2px solid #dee2e6;
        }}
        .header h1 {{ margin: 0 0 4px 0; font-size: 22px; color: #212529; }}
        .header p {{ margin: 0; color: #6c757d; font-size: 13px; }}
        
        .viewport-container {{
            position: relative;
            width: 100%;
            height: calc(100vh - 120px);
            overflow-y: auto;
            overflow-x: auto;
            background-color: #fff;
            border-radius: 8px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.05);
            border: 1px solid #dee2e6;
        }}
        
        .phantom-scrollbar {{
            position: absolute;
            left: 0;
            top: 0;
            right: 0;
            z-index: -1;
        }}
        
        .v-table {{
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
        }}
        
        .col-preview {{ width: 240px; min-width: 240px; position: sticky; left: 0; background: #f8f9fa; z-index: 5; border-right: 2px solid #ced4da; }}
        .col-compare {{ width: 450px; min-width: 400px; }}
        
        th, td {{
            padding: 12px 16px;
            text-align: left;
            vertical-align: top;
            border-bottom: 1px solid #dee2e6;
            border-right: 1px solid #dee2e6;
            box-sizing: border-box;
        }}
        
        th {{
            background-color: #f1f3f5;
            font-weight: 600;
            color: #495057;
            height: 50px;
        }}
        th.col-preview {{ z-index: 10; background-color: #e9ecef; }}
        
        .v-row {{
            height: 460px;
            box-sizing: border-box;
        }}
        
        .video-preview-box {{ display: flex; flex-direction: column; gap: 8px; }}
        .video-title {{ font-size: 13px; font-weight: bold; color: #0d6efd; word-break: break-all; }}
        video {{ width: 100%; border-radius: 4px; background-color: #000; }}
        
        pre[class*="language-"] {{
            margin: 0 !important;
            padding: 10px !important;
            border-radius: 4px !important;
            font-size: 12px !important;
            height: 400px;
            box-sizing: border-box;
            overflow-y: auto;
            white-space: pre-wrap !important;
            word-break: break-all !important;
        }}
        .empty-block {{ color: #adb5bd; font-style: italic; text-align: center; padding: 40px 0; }}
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
    <h1>JSON 组别全量对比 (全屏修复版)</h1>
    <p>底层机制优化：新增全屏状态保护锁，完美支持原生视频全屏放大查看，且保留滚动秒开特性。</p>
</div>

<div class="viewport-container" id="viewport">
    <div class="phantom-scrollbar" id="phantom"></div>
    
    <table class="v-table">
        <thead>
            <tr style="height: 50px;">
                <th class="col-preview">视频预览 & 名称</th>
{th_elements}            </tr>
        </thead>
        <tbody id="v-tbody">
        </tbody>
    </table>
</div>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-core.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-json.min.js"></script>
"""

    # 4. 核心 JS 引擎更新（添加全屏拦截锁）
    js_engine_part = """
    <script>
        const DATA = __DATA_PLACEHOLDER__;
        const FILE_KEYS = __KEYS_PLACEHOLDER__;
        
        const ROW_HEIGHT = 460;   
        const HEADER_HEIGHT = 50; 
        
        const viewport = document.getElementById('viewport');
        const phantom = document.getElementById('phantom');
        const tbody = document.getElementById('v-tbody');
        const table = document.querySelector('.v-table');
        
        const totalHeight = HEADER_HEIGHT + (DATA.length * ROW_HEIGHT);
        phantom.style.height = totalHeight + 'px';
        
        function updateRollView() {
            // 【核心修复】拦截全屏状态
            // 如果检测到当前浏览器有任何元素正在全屏（比如正在全屏播放视频），直接退出重绘函数，保护 DOM
            if (document.fullscreenElement || 
                document.webkitFullscreenElement || 
                document.mozFullScreenElement || 
                document.msFullscreenElement) {
                return; 
            }

            const scrollTop = viewport.scrollTop;
            const viewportHeight = viewport.clientHeight;
            
            let startIndex = Math.floor((scrollTop - HEADER_HEIGHT) / ROW_HEIGHT) - 1;
            let endIndex = Math.ceil((scrollTop - HEADER_HEIGHT + viewportHeight) / ROW_HEIGHT) + 1;
            
            if (startIndex < 0) startIndex = 0;
            if (endIndex > DATA.length) endIndex = DATA.length;
            
            table.style.transform = `translateY(${scrollTop > HEADER_HEIGHT ? startIndex * ROW_HEIGHT : 0}px)`;
            
            let htmlStr = '';
            for (let i = startIndex; i < endIndex; i++) {
                const item = DATA[i];
                const videoTag = item.video_path ? `<video src="${item.video_path}" controls muted preload="metadata"></video>` : '';
                
                htmlStr += `<tr class="v-row">`;
                htmlStr += `<td class="col-preview">
                    <div class="video-preview-box">
                        <div class="video-title">${item.name}</div>
                        ${videoTag}
                    </div>
                </td>`;
                
                FILE_KEYS.forEach(key => {
                    htmlStr += `<td class="col-compare">`;
                    if (item.columns[key] !== null) {
                        htmlStr += `
                            <div class="badge ${key}">${key}</div>
                            <pre class="language-json"><code class="language-json">${item.columns[key]}</code></pre>
                        `;
                    } else {
                        htmlStr += `<div class="empty-block">该文件未包含此条目</div>`;
                    }
                    htmlStr += `</td>`;
                });
                
                htmlStr += `</tr>`;
            }
            
            tbody.innerHTML = htmlStr;
            
            tbody.querySelectorAll('code.language-json').forEach(block => {
                Prism.highlightElement(block);
            });
        }
        
        viewport.addEventListener('scroll', updateRollView);
        window.addEventListener('resize', updateRollView);
        
        updateRollView();
    </script>
</body>
</html>
"""

    js_engine_part = js_engine_part.replace("__DATA_PLACEHOLDER__", json.dumps(frontend_rows, ensure_ascii=False))
    js_engine_part = js_engine_part.replace("__KEYS_PLACEHOLDER__", json.dumps(file_keys))
    
    final_html = html_header_part + js_engine_part
    output_path.write_text(final_html, encoding="utf-8")
    print(f"全屏修复版 HTML 已成功生成: {output_path.resolve()}")

if __name__ == "__main__":
    input_files = {
        'nodesc': 'tmp/action/n78_nodesc.json',
        'desc': 'tmp/action/n78.json',
        'bottle': 'tmp/action/n78_bottle.json'
    }
    output_html = "tmp/action/compare_result.html"
    generate_html_virtual_scroll_fix(input_files, output_html)