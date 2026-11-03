# 禁止修改此文件
import os

from openai import OpenAI

deepseek_client = OpenAI(api_key=os.environ.get('DEEPSEEK_API_KEY'), base_url="https://api.deepseek.com/")

def llm_call(messages: list, model: str) -> str:
    if model == "deepseek-flash":
        completion = deepseek_client.chat.completions.create(
            model=model,
            messages=messages,
            stream=False,
            extra_body={"thinking": {"type": "disabled"}},
        )
    else:
        raise ValueError(
            f"Unknown model '{model}'. Add a dispatch branch in src/llm_api.py "
            f"and register the name in SUPPORTED_MODELS."
        )
    content = completion.choices[0].message.content

    return content


if __name__ == "__main__":
    messages = [
        {"role": "user", "content": "给我讲一个笑话。"},
    ]
    content = llm_call(messages=messages, model='deepseek-flash')
    print(content)
