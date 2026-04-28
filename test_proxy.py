"""
test_proxy.py - 本地测试代理是否正常工作
用法: python test_proxy.py
"""

import asyncio
import json
from aiohttp import ClientSession

# 代理地址（根据你的实际端口调整）
PROXY_URL = "http://127.0.0.1:18080/volcengine/api/coding/v3/chat/completions"

# 测试请求体（模拟 IDE 发送的请求）
TEST_BODY = {
    "model": "doubao-1-5-pro-32k-250115",
    "messages": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello, say hi only."}
    ],
    "max_tokens": 10
}

async def test_proxy():
    async with ClientSession() as session:
        print(f"→ 发送请求到代理: {PROXY_URL}")
        print(f"→ 请求体: {json.dumps(TEST_BODY, ensure_ascii=False, indent=2)}")
        print()
        
        try:
            async with session.post(
                PROXY_URL,
                headers={"Content-Type": "application/json"},
                json=TEST_BODY,
                timeout=30
            ) as resp:
                print(f"← 代理返回状态: {resp.status}")
                print(f"← 响应头: {dict(resp.headers)}")
                print()
                
                body = await resp.read()
                try:
                    data = json.loads(body.decode("utf-8"))
                    print(f"← 响应体 (JSON):")
                    print(json.dumps(data, ensure_ascii=False, indent=2))
                except json.JSONDecodeError:
                    print(f"← 响应体 (原始):")
                    print(body.decode("utf-8", errors="replace"))
                
                if resp.status == 200:
                    print("\n✅ 代理转发成功！")
                else:
                    print(f"\n❌ 代理转发失败，状态码: {resp.status}")
                    
        except Exception as e:
            print(f"\n❌ 请求异常: {type(e).__name__}: {e}")
            print("\n可能原因:")
            print("  1. 代理程序未启动")
            print("  2. 端口不对（检查实际端口）")
            print("  3. 代理内部报错")

if __name__ == "__main__":
    print("=" * 60)
    print("代理本地测试脚本")
    print("=" * 60)
    print()
    print("请先确保 CodingPlanUsageMonitor 正在运行，")
    print("然后在下方输入代理端口号（默认 18080）：")
    port = input("端口 [18080]: ").strip()
    if port:
        PROXY_URL = f"http://127.0.0.1:{port}/volcengine/api/coding/v3/chat/completions"
    
    print()
    print("注意：这个测试会向你的火山引擎 API 发送真实请求，")
    print("      但只是简单的 'say hi'，token 消耗极小。")
    confirm = input("确认测试? (y/n): ").strip().lower()
    if confirm == "y":
        print()
        asyncio.run(test_proxy())
    else:
        print("已取消测试")
