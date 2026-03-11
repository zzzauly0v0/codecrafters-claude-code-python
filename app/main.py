import argparse
import os
import sys
import json

from openai import OpenAI

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()
    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    # 工具声明 (发起请求并获取模型回复的核心方法)
    chat = client.chat.completions.create(
        model="anthropic/claude-haiku-4.5",
        messages=[{"role": "user", "content": args.p}],
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "Read",
                    "description": "Read and return the contents of a file",
                    # 描述函数参数的json格式
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {
                                "type": "string",
                                "description": "The path to the file to read"
                            }
                        },
                        "required": ["file_path"]
                    }
                }
            }
        ]

    )

    if not chat.choices or len(chat.choices) == 0:
        raise RuntimeError("no choices in response")

    # 模型生成的具体消息
    message = chat.choices[0].message
    # 调用的工具数组
    tool_calls = message.tool_calls
    if tool_calls:
        first_call = tool_calls[0]
        function_name = first_call.function.name
        # 提取第一个tool_calls并获取函数名和参数
        arguments_json = first_call.function.arguments
        # 转换为json字符串
        arguments = json.loads(arguments_json)
        # 获取需要操作的文件信息
        file_path = arguments["file_path"]
        with open(file_path,"r") as f:
            content = f.read()
        print(content)
    else:
        print(chat.choices[0].message.content)

    # You can use print statements as follows for debugging, they'll be visible when running tests.
    print("Logs from your program will appear here!", file=sys.stderr)

    # TODO: Uncomment the following line to pass the first stage
    print(chat.choices[0].message.content)


if __name__ == "__main__":
    main()
