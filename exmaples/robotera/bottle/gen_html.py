import json
from collections import defaultdict
from pathlib import Path


def generate_html_dom_pool(
    file_mapping: dict[str, str | Path], output_html_path: str | Path
) -> None:
    """读取多组不同结构的 JSON 列表，通过 name 字段对齐。

    引入【DOM 节点复用池】技术，固定可视区 HTML 元素，滚动时仅更新数据不销毁视频组件，并自动加载同名 .vtt
    字幕。
    """
    output_path = Path(output_html_path)
    aligned_data = defaultdict(dict)
    all_names = set()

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

    frontend_rows = []
    for name in sorted_names:
        relative_video_path = f"videos/{name}"
        # 动态替换后缀生成对应的 vtt 路径（例如 videos/abc.mp4 -> videos/abc.vtt）
        video_path_obj = Path(relative_video_path)
        relative_vtt_path = str(video_path_obj.with_suffix(".vtt"))

        row_data = {
            "name": name,
            "video_path": relative_video_path,
            "vtt_path": relative_vtt_path,  # 注入字幕路径
            "columns": {},
        }

        for key in file_keys:
            item_data = aligned_data[name].get(key)
            if item_data is not None:
                row_data["columns"][key] = json.dumps(
                    item_data, ensure_ascii=False, indent=4
                )
            else:
                row_data["columns"][key] = None

        frontend_rows.append(row_data)

    th_elements = "".join(
        [
            f'                <th class="col-compare">组别: {key}</th>\n'
            for key in file_keys
        ]
    )

    html_header_part = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>JSON 组别多维度对比 (节点复用零转圈版)</title>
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
        
        /* 固定复用行容器的高度与绝对定位 */
        .v-row {{
            position: absolute;
            left: 0;
            width: 100%;
            height: 460px;
            box-sizing: border-box;
            display: flex;
        }}
        .v-row td {{ height: 100%; flex-shrink: 0; }}
        
        .video-preview-box {{ display: flex; flex-direction: column; gap: 8px; }}
        .video-title {{ font-size: 13px; font-weight: bold; color: #0d6efd; word-break: break-all; }}
        video {{ width: 100%; border-radius: 4px; background-color: #000; }}
        video::cue {{
            font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, Courier, monospace;
            
            font-size: 42px; 
            background: rgba(0, 0, 0, 0.7); 
            color: #fff;
        }}
        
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
        .empty-block {{ color: #adb5bd; font-style: italic; text-align: center; padding: 40px 0; width: 100%; }}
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
    <h1>JSON 组别全量对比 </h1>
</div>

<div class="viewport-container" id="viewport">
    <div class="phantom-scrollbar" id="phantom"></div>
    
    <table class="v-table">
        <thead>
            <tr style="height: 50px; display: flex;">
                <th class="col-preview">视频预览 & 名称</th>
{th_elements}            </tr>
        </thead>
        <tbody id="v-tbody" style="position: relative;">
            <!-- 这里会由 JS 在初始化时填入固定数量的骨架行，后续滚动绝不销毁 -->
        </tbody>
    </table>
</div>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-core.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-json.min.js"></script>
"""

    js_engine_part = """
    <script>
        const DATA = __DATA_PLACEHOLDER__;
        const FILE_KEYS = __KEYS_PLACEHOLDER__;
        
        const ROW_HEIGHT = 460;   
        const HEADER_HEIGHT = 50; 
        const POOL_SIZE = 8; // 复用池大小（根据显示器视口高度，通常 6-8 个容器足以覆盖）
        
        const viewport = document.getElementById('viewport');
        const phantom = document.getElementById('phantom');
        const tbody = document.getElementById('v-tbody');
        
        const totalHeight = DATA.length * ROW_HEIGHT;
        phantom.style.height = (totalHeight + HEADER_HEIGHT) + 'px';
        
        // 1. 初始化阶段：一次性创建固定数量的 DOM 槽位，塞入复用池，后续滚动时只改内容、绝不销毁节点
        const domPool = [];
        for (let i = 0; i < POOL_SIZE; i++) {
            const tr = document.createElement('tr');
            tr.className = 'v-row';
            tr.style.display = 'none'; // 默认隐藏
            
            // 构建内部的基础骨架
            let innerHTML = `
                <td class="col-preview">
                    <div class="video-preview-box">
                        <div class="video-title"></div>
                        <video controls muted preload="auto"></video>
                    </div>
                </td>
            `;
            
            FILE_KEYS.forEach(key => {
                innerHTML += `
                    <td class="col-compare" data-key="${key}">
                        <div class="cell-content"></div>
                    </td>
                `;
            });
            
            tr.innerHTML = innerHTML;
            tbody.appendChild(tr);
            
            // 缓存节点引用，避免高频 querySelector 损耗性能
            domPool.push({
                rowNode: tr,
                titleNode: tr.querySelector('.video-title'),
                videoNode: tr.querySelector('video'),
                columns: FILE_KEYS.reduce((acc, key) => {
                    acc[key] = tr.querySelector(`[data-key="${key}"] .cell-content`);
                    return acc;
                }, {})
            });
        }
        
        // 2. 核心调度渲染引擎：只做局部赋值，不做重绘
        function updateRollView() {
            if (document.fullscreenElement || document.webkitFullscreenElement) return;

            const scrollTop = viewport.scrollTop;
            const viewportHeight = viewport.clientHeight;
            
            let startIndex = Math.floor(scrollTop / ROW_HEIGHT) - 1;
            let endIndex = Math.ceil((scrollTop + viewportHeight) / ROW_HEIGHT) + 1;
            
            if (startIndex < 0) startIndex = 0;
            if (endIndex > DATA.length) endIndex = DATA.length;
            
            // 标记哪些 DOM 槽位正在被使用
            let poolIndex = 0;
            
            for (let i = startIndex; i < endIndex; i++) {
                if (poolIndex >= POOL_SIZE) break; // 防止超出复用池承载能力
                
                const item = DATA[i];
                const slot = domPool[poolIndex];
                
                // 计算当前行的绝对定位 Top 值值
                slot.rowNode.style.top = (i * ROW_HEIGHT) + 'px';
                slot.rowNode.style.display = 'flex';
                
                // A. 动态替换视频和标题（如果 src 一致，浏览器会自动跳过，完全不转圈）
                slot.titleNode.innerText = item.name;
                if (item.video_path) {
                    slot.videoNode.style.display = 'block';
                    if (slot.videoNode.getAttribute('src') !== item.video_path) {
                        slot.videoNode.src = item.video_path;
                        
                        // 清理并重新挂载字幕轨道，彻底解决滚动复用时字幕错乱残留问题
                        const existTrack = slot.videoNode.querySelector('track');
                        if (existTrack) existTrack.remove();
                        
                        if (item.vtt_path) {
                            const track = document.createElement('track');
                            track.kind = 'subtitles';
                            track.src = item.vtt_path;
                            track.srclang = 'zh';
                            track.label = '中文';
                            track.default = true;
                            slot.videoNode.appendChild(track);
                        }
                    }
                } else {
                    slot.videoNode.style.display = 'none';
                    slot.videoNode.src = '';
                    const existTrack = slot.videoNode.querySelector('track');
                    if (existTrack) existTrack.remove();
                }
                
                // B. 动态替换数据对比列
                FILE_KEYS.forEach(key => {
                    const cellContainer = slot.columns[key];
                    const rawJson = item.columns[key];
                    
                    if (rawJson !== null) {
                        // 只有内容发生变更时才进行内部重洗
                        if (cellContainer.getAttribute('data-raw') !== rawJson) {
                            cellContainer.setAttribute('data-raw', rawJson);
                            cellContainer.innerHTML = `
                                <div class="badge ${key}">${key}</div>
                                <pre class="language-json"><code class="language-json">${rawJson}</code></pre>
                            `;
                            // 局部精准触发高亮
                            Prism.highlightElement(cellContainer.querySelector('code'));
                        }
                    } else {
                        cellContainer.removeAttribute('data-raw');
                        cellContainer.innerHTML = `<div class="empty-block">该文件未包含此条目</div>`;
                    }
                });
                
                poolIndex++;
            }
            
            // 将剩余未用到的 DOM 槽位隐藏隐藏，避免残影
            for (let i = poolIndex; i < POOL_SIZE; i++) {
                domPool[i].rowNode.style.display = 'none';
                domPool[i].videoNode.src = ''; // 释放不再可见的视频流
                const existTrack = domPool[i].videoNode.querySelector('track');
                if (existTrack) existTrack.remove();
            }
        }
        
        viewport.addEventListener('scroll', updateRollView);
        window.addEventListener('resize', updateRollView);
        
        updateRollView();
    </script>
</body>
</html>
"""

    js_engine_part = js_engine_part.replace(
        "__DATA_PLACEHOLDER__", json.dumps(frontend_rows, ensure_ascii=False)
    )
    js_engine_part = js_engine_part.replace(
        "__KEYS_PLACEHOLDER__", json.dumps(file_keys)
    )

    final_html = html_header_part + js_engine_part
    output_path.write_text(final_html, encoding="utf-8")
    print(f"节点复用零转圈版 HTML 已成功生成: {output_path.resolve()}")


if __name__ == "__main__":
    input_files = {
        "bottle": "tmp/action/n78_bottle.json",
        "nodesc": "tmp/action/n78_nodesc.json",
        "desc": "tmp/action/n78.json",
    }
    output_html = "tmp/action/compare_result.html"
    generate_html_dom_pool(input_files, output_html) # type: ignore