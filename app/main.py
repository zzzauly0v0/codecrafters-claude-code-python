import argparse
import json
import os
import subprocess
from typing import List

from openai import OpenAI
from openai.types.chat import (
    ChatCompletionMessageParam, # 通用对话消息
    ChatCompletionToolUnionParam, # 工具定义联合体
    ChatCompletionUserMessageParam, # 用户消息专用
    ChatCompletionFunctionToolParam, # 函数工具细节
    ChatCompletionAssistantMessageParam , # 正常消息
    ChatCompletionToolMessageParam # 工具信息
)

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    # 定义对话角色信息(初始化的信息)
    user_message: ChatCompletionUserMessageParam = {"role": "user", "content": args.p}
    # 定义对话历史列表,用户消息
    messages: List[ChatCompletionMessageParam] = [user_message]
    # 工具调用联合
    read_tool: ChatCompletionFunctionToolParam = {
        "type": "function",
        "function": {
            "name": "Read",
            "description": "Read and return the contents of a file",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The path to the file to read",
                    }
                },
                "required": ["file_path"],
            },
        },
    }
    write_tool: ChatCompletionFunctionToolParam = {
        "type": "function",
        "function": {
            "name": "Write",
            "description": "Write content to a file",
            "parameters": {
                "type": "object",
                "required": ["file_path","content"],
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The path of the file to write to",
                    },
                    "content": {
                        "type": "string",
                        "description": "The content to write to the file"
                    }
                }
            }
        }
    }
    bash_tool: ChatCompletionFunctionToolParam = {
        "type": "function",
        "function": {
            "name": "Bash",
            "description": "Execute a shell command",
            "parameters": {
                "type": "object",
                "required": ["command"],
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The command to execute",
                    }
                }
            }
        }
    }
    # 工具列表联合
    tools: List[ChatCompletionToolUnionParam] = [read_tool, write_tool, bash_tool]
    # 代理循环功能
    while True:
        chat = client.chat.completions.create(
            model="anthropic/claude-haiku-4.5",
            messages=messages,
            tools=tools,
        )
        if not chat.choices or len(chat.choices) == 0:
            raise RuntimeError("no choices in response")
        response_message = chat.choices[0].message
        # # 记录助手的响应
        # assistant_message: ChatCompletionAssistantMessageParam = {
        #     "role":"assistant",
        #     "content": response_message.content or "",
        # }
        # # 添加到messages数组中
        # if response_message.tool_calls:
        #     assistant_message["tool_calls"] = response_message.tool_calls
        # messages.append(assistant_message)
        messages.append(response_message.to_dict())
        if response_message.tool_calls:
            for tc in chat.choices[0].message.tool_calls or []:
                if tc.function.name == "Read":
                    args = json.loads(tc.function.arguments)
                    file_path = args["file_path"]
                    with open(file_path,"r") as f:
                        content = f.read()
                    tool_message: ChatCompletionToolMessageParam = {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": content,
                    }
                    messages.append(tool_message)
                if tc.function.name == "Write":
                    args = json.loads(tc.function.arguments)
                    file_path = args["file_path"]
                    content = args["content"]
                    directory = os.path.dirname(file_path)
                    if directory and not os.path.exists(directory):
                        os.makedirs(directory, exist_ok=True)
                    try:
                        with open(file_path,"w") as f:
                            f.write(content)
                    except Exception as e:
                        print(e)
                    tool_message: ChatCompletionToolMessageParam = {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": content,
                    }
                    messages.append(tool_message)
                if tc.function.name == "Bash":
                    args = json.loads(tc.function.arguments)
                    command = args["command"]
                    result = subprocess.run(command, capture_output=True, text=True, shell=True)
                    if result.stderr:
                        tool_output = result.stderr
                    else:
                        tool_output = result.stdout
                    tool_message: ChatCompletionToolMessageParam = {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_output,
                    }
                    messages.append(tool_message)
            continue
        if chat.choices[0].message.content:
            # 获取最推荐的消息
            print(chat.choices[0].message.content)
        if chat.choices[0].finish_reason == "stop":
            exit(0)


if __name__ == "__main__":
    main()