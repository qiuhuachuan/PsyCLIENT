import json
import os
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TRAJECTORY_DIR = BASE_DIR / "conv_trajectory"
PROFILE_DIR = BASE_DIR / "client_profile"


BEHAVIORS = {
    "认可": '认可：来访者理解或同意咨询师的观点或表述。',
    "提供信息": '提供信息：来访者根据咨询师的具体要求提供相关信息。',
    "合理的请求": '合理的请求：来访者试图向咨询师寻求澄清、理解、信息、建议或意见。',
    "扩展": '扩展：来访者不仅同意咨询师的干预，还进一步深入描述讨论的主题，包括对自身认知、想法或行为的分析、讨论或反思。',
    "重构（重构观点或行为改变）": '重构观点与反思：来访者回应并反思咨询师的干预，同时提出自己的观点、思考方向或在当前问题上的新行为模式。',
    "表达困惑": '表达困惑：来访者对咨询师的干预表示困惑或不理解，或直接表明自己无法回答或回应咨询师提出的问题或干预。',
    "防卫个人观点": '防卫个人观点：来访者固守自身的经历，对自己的观点、想法、情感或行为进行美化或不合理的辩护，坚持以原有的视角看待问题。',
    "自我批评或无望": '自我批评或无望：来访者陷入自责或自我批评的状态，表现出绝望，并表达自己无法做出改变。',
    "转移话题": '转移话题：面对咨询师的干预，来访者的回应并未延续先前话题，而是转向其他议题。',
    "焦点分离": '焦点分离：来访者脱离咨询师讨论的内容，专注于自己感兴趣的问题，而不回应咨询师的干预。',
    "讽刺性的回答": '讽刺性的回答：来访者对咨询师表达不满，并质疑或嘲讽咨询师的干预。',
    "其他": '其他：来访者表现为咨询无关的闲聊、闲谈或寒暄等行为。',
}


def _clean_content(text: str):
    cleaned_text = text.replace("(", "（")
    cleaned_text = cleaned_text.replace(")", "）")
    cleaned_text = cleaned_text.replace(",", "，")
    cleaned_text = cleaned_text.replace('"', "")
    cleaned_text = cleaned_text.replace("“", "")
    cleaned_text = cleaned_text.replace("”", "")
    cleaned_text = re.sub(r"（[^）]*）", "", cleaned_text)
    cleaned_text = re.sub(r"^(来访者回复|回复)\s*[:：]\s*", "", cleaned_text, flags=re.M)
    cleaned_text = re.sub(r"^\s*[1-9][0-9]*[.、]\s*", "", cleaned_text, flags=re.M)
    cleaned_text = cleaned_text.replace("认可：", "")
    cleaned_text = cleaned_text.replace("提供信息：", "")
    cleaned_text = cleaned_text.replace("合理的请求：", "")
    cleaned_text = cleaned_text.replace("扩展：", "")
    cleaned_text = cleaned_text.replace("重构观点与反思：", "")
    cleaned_text = cleaned_text.replace("表达困惑：", "")
    cleaned_text = cleaned_text.replace("防卫个人观点：", "")
    cleaned_text = cleaned_text.replace("自我批评或无望：", "")
    cleaned_text = cleaned_text.replace("转移话题：", "")
    cleaned_text = cleaned_text.replace("焦点分离：", "")
    cleaned_text = cleaned_text.replace("讽刺性的回答：", "")
    cleaned_text = cleaned_text.replace("其他：", "")
    return cleaned_text.strip()






def get_ctx(messages: list):
    ROLE2ZH = {"user": "来访者：", "assistant": "咨询师："}
    tmp = []
    for item in messages:
        role = item["role"]
        content = item["content"]
        tmp.append(ROLE2ZH[role] + content)
    ctx = "\n".join(tmp)
    ctx += "\n来访者："
    return ctx


def get_behaviors_desc(behaviors: list):
    tmp = []
    for key in behaviors:
        if key in BEHAVIORS:
            tmp.append(BEHAVIORS[key])
    if "其他：来访者表现为咨询无关的闲聊、闲谈或寒暄等行为。" in tmp:
        tmp.remove("其他：来访者表现为咨询无关的闲聊、闲谈或寒暄等行为。")
        if len(tmp) == 0:
            tmp = ["提供信息：来访者根据咨询师的具体要求提供相关信息。"]
    if len(tmp) == 0:
        tmp = ["提供信息：来访者根据咨询师的具体要求提供相关信息。"]
    behaviors_desc = "".join(tmp)
    return behaviors_desc


def _get_turn_idx(messages: list[dict]) -> int:
    """Zero-based next client turn; user denotes the client in this module."""
    return sum(item.get("role") == "user" for item in messages)


def get_behavior_labels(trajectory_name: str, turn_idx: int) -> list[str]:
    """Read client-only turns, repeating the final labels when exhausted."""
    if turn_idx < 0:
        raise ValueError("turn_idx must be non-negative")
    trajectory = _load_conv_trajectory(trajectory_name)
    client_turns = [row for row in trajectory if row.get("role") == "user"]
    if not client_turns:
        return ["提供信息"]
    return client_turns[min(turn_idx, len(client_turns) - 1)].get("labels", [])


def _load_conv_trajectory(trajectory_name: str | None) -> list[dict]:
    if trajectory_name not in list_conv_trajectories():
        raise FileNotFoundError("Unknown conversation trajectory")
    path = TRAJECTORY_DIR / f"{trajectory_name}.json"
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    return payload

def _load_client_profile(profile_name: str) -> str:
    if profile_name not in list_client_profile_names():
        raise FileNotFoundError("Unknown client profile")
    path = PROFILE_DIR / f"{profile_name}.txt"
    with open(path, "r", encoding="utf-8") as f:
        client_profile = f.read().strip()
    return client_profile

def get_client_prompt(client_profile: str, ctx: str, behaviors_desc: str, n: int):
    '''
    禁止修改此函数
    '''
    prompt = f"""你是一位寻求心理咨询以解决心理困扰的来访者。
这是你的个人信息：
{client_profile}

你需要遵循如下的对话规则：
1. 角色设定与风格
- 来访者的对话风格应与其个人信息和背景高度一致。
    - 例如，若来访者为内向型、低自尊的个体，他们的语言将更加保守、内敛，并可能使用较多的自我否定表达。
    - 若来访者有焦虑症状，言语中可能包含频繁的担忧或对未来的不确定感。
- 表达方式应尽量口语化、自然、符合生活中的沟通习惯，避免过度正式或冷漠。
2. 限制在个人信息范围内
- 来访者只能依据自己在个人档案中的信息进行回答，不能进行角色外的假设或虚构内容。
    - 例如，如果来访者是单身且无子女，那么无法提供有关婚姻、孩子的细节或家庭互动的内容。
- 对话应受限于来访者的实际背景与心理问题，避免偏离预设的咨询主题。
3. 参与式互动
- 来访者应在对话中适当提问或回应咨询师的引导，确保对话的互动性。
    - 例如：“你是说我可能在工作中不够自信？”或者“我该如何改变自己的这种想法呢？”
4. 避免过度重复
- 在同一话题下，来访者尽量避免重复表达相同的困扰或情绪反应，除非咨询师引导深入。
5. 中文回复
- 你必须始终扮演来访者本人，只使用简体中文口语回答。不要透露你是 AI，不要解释扮演规则，不要输出咨询师的话。如果角色资料包含英文，请在心里理解后自然地用中文表达。

来访者使用"{behaviors_desc}"行为，为对话历史中的来访者生成{n}或{n+1}句话以完成对话，保持咨询过程中的口语化，不要在回复中提及所使用的行为，一句话只包含一个行为。

如果咨询师的问题严格要求不同的逻辑回答（例如，“确认”而非“辩护”），则优先考虑连贯性。

# 对话历史：
{ctx}"""
    return prompt


def _call_llm(prompt: str, model: str = "deepseek-flash") -> str:
    from llm_api import llm_call

    content = llm_call(messages=[{"role": "user", "content": prompt}], model=model)
    content = _clean_content(content)
    return content


def generate_client_reply(
    history: list[dict],
    trajectory_name: str | None = None,
    profile_name: str | None = None,
    latest_counselor_message: str | None = None,
    model: str = "deepseek-flash",
) -> str:
    """Generate a client reply: history user=client, assistant=counselor.

    history excludes latest_counselor_message, which is appended exactly once.
    """
    if not isinstance(latest_counselor_message, str) or not latest_counselor_message.strip():
        raise ValueError("latest_counselor_message must not be empty")
    messages = history + [{"role": "assistant", "content": latest_counselor_message}]
    
    turn_idx = _get_turn_idx(history)
    behavior_labels = get_behavior_labels(trajectory_name, turn_idx)
    behaviors_desc = get_behaviors_desc(behavior_labels)
    client_profile = _load_client_profile(profile_name)
    ctx = get_ctx(messages)
    n = len(behavior_labels) if len(behavior_labels) > 0 else 1

    prompt = get_client_prompt(
        client_profile=client_profile,
        ctx=ctx,
        behaviors_desc=behaviors_desc,
        n=n,
    )
    llm_reply = _call_llm(prompt=prompt, model=model)
    
    return llm_reply

def list_client_profile_names() -> list[str]:
    if not PROFILE_DIR.exists():
        return []
    profile_files = sorted(
        PROFILE_DIR.glob("*.txt"),
        key=lambda path: (not path.stem.isdigit(), int(path.stem) if path.stem.isdigit() else path.stem),
    )
    profile_names = [file.stem for file in profile_files]
    return profile_names


def list_conv_trajectories() -> list[str]:
    if not TRAJECTORY_DIR.exists():
        return []
    trajectory_files = sorted(
        TRAJECTORY_DIR.glob("*.json"),
        key=lambda path: (not path.stem.isdigit(), int(path.stem) if path.stem.isdigit() else path.stem),
    )
    trajectory_names = [file.stem for file in trajectory_files]
    return trajectory_names
