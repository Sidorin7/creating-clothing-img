import base64
import json
import os
from typing import List

from openai import AsyncOpenAI

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

ANALYZE_PROMPT = """
You are a wardrobe stylist. Follow the rules:
1. Virtually crop around the clothing to focus attention.
2. Return the category as one of: top, bottom, shoes, accessory.
3. Colors must be hex codes or plain words if ambiguous.
4. Styles must be one of: casual, streetwear, classic, sport.
5. Respond with JSON only:
{ "type": "...", "colors": ["..."], "style": "..." }
""".strip()

OUTFIT_PROMPT_TEMPLATE = """Generate a realistic outfit image using the following clothing items.
Combine them into a stylish, modern outfit. No visible face.
Studio lighting, high quality.
Items:
{items}
""".strip()


async def analyze_clothing(image_path) -> dict:
    if not client:
        raise RuntimeError("OPENAI_API_KEY is required for analysis")
    image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    response = await client.responses.create(
        model="gpt-4o-mini",
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "clothing_schema",
                "schema": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string"},
                        "colors": {"type": "array", "items": {"type": "string"}},
                        "style": {"type": "string"},
                    },
                    "required": ["type", "colors", "style"],
                },
            },
        },
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": ANALYZE_PROMPT},
                    {
                        "type": "input_image",
                        "image_url": f"data:image/jpeg;base64,{image_b64}",
                    },
                ],
            }
        ],
    )
    content = response.output[0].content[0].text
    return json.loads(content)


def build_outfit_prompt(items: List[dict]) -> str:
    lines = []
    for idx, item in enumerate(items, start=1):
        colors = ", ".join(item["colors"])
        lines.append(
            f"{idx}. {item['type'].title()} in {colors} ({item['style']})"
        )
    return OUTFIT_PROMPT_TEMPLATE.format(items="\n".join(lines))


async def generate_outfit_image(prompt: str) -> bytes:
    if not client:
        raise RuntimeError("OPENAI_API_KEY is required for generation")
    response = await client.images.generate(
        model="dall-e-3",
        prompt=prompt,
        size="1024x1024",
        quality="high",
        n=1,
    )
    return base64.b64decode(response.data[0].b64_json)