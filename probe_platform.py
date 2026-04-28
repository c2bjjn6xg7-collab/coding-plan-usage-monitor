"""
probe_platform.py — 自动探测新平台 API 的请求/响应格式 + 性能计时

用法:
    python probe_platform.py <platform_type> <base_url> <api_key> [model_name]

示例:
    python probe_platform.py qianfan https://qianfan.baidubce.com/v2 sk-xxx ernie-4.0
    python probe_platform.py jdcloud https://api.jdcloud.com/joycode/v1 sk-xxx jd-model-1
"""

import sys
import json
import asyncio
import aiohttp
import time


async def probe(platform_type: str, base_url: str, api_key: str, model: str):
    print("=" * 60)
    print(f"探测平台: {platform_type}")
    print(f"Base URL: {base_url}")
    print(f"Model:    {model}")
    print("=" * 60)

    # 构造请求体（使用最通用的 OpenAI-compatible 格式）
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 50,  # 稍微大一点以便测量吞吐
    }

    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    print("\n【发送的请求体 (Request Body)】")
    print(json.dumps(payload, indent=2, ensure_ascii=False))

    print(f"\n【请求目标 URL】")
    print(url)

    print("\n【等待响应...】")
    try:
        async with aiohttp.ClientSession() as session:
            t_start = time.perf_counter()

            async with session.post(
                url,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                t_first_byte = time.perf_counter()
                print(f"\n【响应状态码】 {resp.status}")

                print("\n【响应头 (Response Headers)】")
                for key, value in resp.headers.items():
                    if key.lower() in ("authorization", "x-auth-token"):
                        value = value[:10] + "***"
                    print(f"  {key}: {value}")

                body = await resp.read()
                t_complete = time.perf_counter()

                try:
                    data = json.loads(body.decode("utf-8"))
                except json.JSONDecodeError:
                    data = None

                if data:
                    print("\n【响应体 (Response Body)】")
                    print(json.dumps(data, indent=2, ensure_ascii=False))

                    # Auto-detect usage field
                    usage = data.get("usage")
                    if usage:
                        print("\n【自动检测到的 usage 字段】")
                        print(json.dumps(usage, indent=2, ensure_ascii=False))
                    else:
                        print("\n⚠️ 响应体中未找到 'usage' 字段")

                    resp_model = data.get("model")
                    if resp_model:
                        print(f"\n【响应中的 model 字段】 {resp_model}")
                else:
                    print("\n【原始响应 (非 JSON)】")
                    print(body.decode("utf-8", errors="replace")[:1000])

                # ── 性能计时 ──────────────────────────────────────
                print("\n" + "─" * 40)
                print("【性能计时】")
                print("─" * 40)

                ttft_ms = (t_first_byte - t_start) * 1000
                total_ms = (t_complete - t_start) * 1000
                generation_ms = max(0.001, total_ms - ttft_ms)  # avoid divide by zero

                print(f"  首字响应时间 (TTFT): {ttft_ms:.2f} ms")
                print(f"  完整响应时间:        {total_ms:.2f} ms")

                if data and usage:
                    prompt_t = usage.get("prompt_tokens", 0) or 0
                    completion_t = usage.get("completion_tokens", 0) or 0
                    total_t = usage.get("total_tokens", 0) or completion_t

                    if completion_t > 0:
                        throughput = completion_t / (generation_ms / 1000)
                        print(f"  输出 token 数量:     {completion_t}")
                        print(f"  输出速度:            {throughput:.1f} tokens/s")
                    elif total_t > 0:
                        throughput = total_t / (total_ms / 1000)
                        print(f"  总 token 数量:       {total_t}")
                        print(f"  整体速度:            {throughput:.1f} tokens/s")
                    else:
                        print("  无法计算速度: 响应中未包含 token 数量")
                else:
                    print("  无法计算速度: 响应中未包含 usage 字段")

    except Exception as e:
        print(f"\n❌ 请求失败: {e}")
        print("\n可能原因:")
        print("  1. Base URL 不正确")
        print("  2. API Key 无效或已过期")
        print("  3. 模型名不正确")
        print("  4. 需要额外的请求头（如 x-bce-date）")
        print("  5. 网络问题")

    print("\n" + "=" * 60)
    print("探测完成。请复制上方所有输出内容给我。")
    print("=" * 60)


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(1)

    platform_type = sys.argv[1]
    base_url = sys.argv[2]
    api_key = sys.argv[3]
    model = sys.argv[4] if len(sys.argv) > 4 else "default-model"

    asyncio.run(probe(platform_type, base_url, api_key, model))


if __name__ == "__main__":
    main()
