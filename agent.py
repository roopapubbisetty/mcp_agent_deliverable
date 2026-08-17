import asyncio
import json
import os
import sys

from dotenv import load_dotenv
from google import genai
from mcp import Client


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    print("ERROR: GEMINI_API_KEY is missing.")
    print("Add this to your .env file:")
    print("GEMINI_API_KEY=your_api_key")
    sys.exit(1)


# MCP SERVER ADDRESS
MCP_HOST = "127.0.0.1"
MCP_PORT = 8000
MCP_SERVER_URL = f"http://{MCP_HOST}:{MCP_PORT}/mcp"

# Gemini model
GEMINI_MODEL = "gemini-3.6-flash"


# ============================================================
# GEMINI CLIENT
# ============================================================

gemini = genai.Client(
    api_key=GEMINI_API_KEY
)


# ============================================================
# SYSTEM INSTRUCTION
# ============================================================

SYSTEM_INSTRUCTION = """
You are an AI Shopping Assistant.

You help users search for products, get product details,
and compare products.

Rules:

1. Use MCP tools whenever product information is required.
2. Never invent product information.
3. Use search_products for product searches.
4. Use get_product_details for a specific product.
5. Use compare_products when comparing products.
6. Use MCP results to answer the user.
7. Prices are in Indian Rupees.
8. If no products are found, clearly tell the user.
9. Keep answers clear and concise.
"""


# ============================================================
# MCP TOOL -> GEMINI TOOL
# ============================================================

def convert_mcp_tools_to_gemini(mcp_tools):
    """
    Convert MCP v2 tools to Gemini function declarations.
    """

    gemini_tools = []

    for tool in mcp_tools:

        # IMPORTANT:
        # MCP v2 uses input_schema.
        schema = tool.input_schema

        # Convert Pydantic schema to dictionary.
        if hasattr(schema, "model_dump"):
            schema = schema.model_dump()

        elif hasattr(schema, "dict"):
            schema = schema.dict()

        elif not isinstance(schema, dict):
            schema = dict(schema)

        gemini_tools.append(
            {
                "type": "function",
                "name": tool.name,
                "description": tool.description or "",
                "parameters": schema,
            }
        )

    return gemini_tools


# ============================================================
# MCP RESULT -> PYTHON DATA
# ============================================================

def extract_mcp_result(result):
    """
    Convert MCP result into JSON-compatible data.
    """

    structured_content = getattr(
        result,
        "structured_content",
        None,
    )

    if structured_content:
        return structured_content

    output = []

    for item in getattr(
        result,
        "content",
        [],
    ):

        if hasattr(item, "text"):

            text = item.text

            try:
                output.append(
                    json.loads(text)
                )

            except (
                json.JSONDecodeError,
                TypeError,
            ):
                output.append(text)

        else:
            output.append(str(item))

    if len(output) == 1:
        return output[0]

    return output


# ============================================================
# GET GEMINI FUNCTION CALLS
# ============================================================

def get_function_calls(interaction):
    """
    Extract function_call steps from Gemini response.
    """

    calls = []

    for step in getattr(
        interaction,
        "steps",
        [],
    ):

        if getattr(
            step,
            "type",
            None,
        ) == "function_call":

            calls.append(step)

    return calls


# ============================================================
# GEMINI REQUEST
# ============================================================

def call_gemini(
    user_input,
    gemini_tools,
):
    """
    Send a user request to Gemini.
    """

    return gemini.interactions.create(
        model=GEMINI_MODEL,
        input=user_input,
        tools=gemini_tools,
        system_instruction=SYSTEM_INSTRUCTION,
    )


# ============================================================
# MAIN
# ============================================================

async def main():

    print("=" * 60)
    print("       AI SHOPPING ASSISTANT")
    print("=" * 60)

    print()
    print("MCP Server:")
    print(MCP_SERVER_URL)

    print()
    print("Gemini Model:")
    print(GEMINI_MODEL)

    print()
    print("Connecting to MCP Server...")

    try:

        async with Client(
            MCP_SERVER_URL
        ) as client:

            print("Connected successfully.")

            # =================================================
            # DISCOVER TOOLS
            # =================================================

            print()
            print("Discovering MCP tools...")

            tool_result = await client.list_tools()

            mcp_tools = tool_result.tools

            if not mcp_tools:
                print("ERROR: No MCP tools discovered.")
                return

            print()
            print("Discovered MCP tools:")

            for tool in mcp_tools:

                print(
                    f"  - {tool.name}:"
                )

                print(
                    f"    {tool.description or 'No description'}"
                )

            # =================================================
            # CONVERT TO GEMINI TOOLS
            # =================================================

            gemini_tools = (
                convert_mcp_tools_to_gemini(
                    mcp_tools
                )
            )

            print()
            print(
                "Gemini is ready to use the MCP tools."
            )

            print()
            print("-" * 60)
            print("Type 'exit' or 'quit' to stop.")
            print("-" * 60)

            # =================================================
            # CHAT LOOP
            # =================================================

            while True:

                print()

                user_input = input(
                    "You: "
                ).strip()

                if not user_input:
                    continue

                if user_input.lower() in {
                    "exit",
                    "quit",
                    "q",
                }:

                    print()
                    print("Goodbye!")
                    break

                # =================================================
                # FIRST GEMINI CALL
                # =================================================

                print()
                print(
                    "[Gemini is deciding which MCP tool to use...]"
                )

                try:

                    interaction = call_gemini(
                        user_input,
                        gemini_tools,
                    )

                except Exception as exc:

                    print()
                    print("Gemini API Error:")
                    print(type(exc).__name__)
                    print(exc)
                    continue

                # =================================================
                # FIND TOOL CALLS
                # =================================================

                function_calls = (
                    get_function_calls(
                        interaction
                    )
                )

                # =================================================
                # NO TOOL NEEDED
                # =================================================

                if not function_calls:

                    print()
                    print("Assistant:")

                    print(
                        interaction.output_text
                    )

                    continue

                # =================================================
                # EXECUTE MCP TOOLS
                # =================================================

                function_results = []

                known_tools = {
                    tool.name
                    for tool in mcp_tools
                }

                for function_call in function_calls:

                    tool_name = (
                        function_call.name
                    )

                    arguments = (
                        function_call.arguments
                        or {}
                    )

                    print()
                    print(
                        f"[Agent selected MCP tool: "
                        f"{tool_name}]"
                    )

                    print(
                        f"[Arguments: {arguments}]"
                    )

                    # -----------------------------------------
                    # VERIFY TOOL
                    # -----------------------------------------

                    if tool_name not in known_tools:

                        tool_output = {
                            "error": (
                                f"Unknown MCP tool: "
                                f"{tool_name}"
                            )
                        }

                    else:

                        # -----------------------------------------
                        # CALL MCP TOOL
                        # -----------------------------------------

                        try:

                            mcp_result = (
                                await client.call_tool(
                                    tool_name,
                                    arguments,
                                )
                            )

                            if getattr(
                                mcp_result,
                                "is_error",
                                False,
                            ):

                                tool_output = {
                                    "error":
                                        extract_mcp_result(
                                            mcp_result
                                        )
                                }

                            else:

                                tool_output = (
                                    extract_mcp_result(
                                        mcp_result
                                    )
                                )

                        except Exception as exc:

                            tool_output = {
                                "error": str(exc)
                            }

                    # -----------------------------------------
                    # DISPLAY MCP RESULT
                    # -----------------------------------------

                    print()
                    print(
                        "[MCP Server returned:]"
                    )

                    print(
                        json.dumps(
                            tool_output,
                            indent=2,
                            ensure_ascii=False,
                        )
                    )

                    # -----------------------------------------
                    # GEMINI FUNCTION RESULT
                    # -----------------------------------------

                    function_results.append(
                        {
                            "type": "function_result",
                            "name": tool_name,
                            "call_id": function_call.id,
                            "result": [
                                {
                                    "type": "text",
                                    "text": json.dumps(
                                        tool_output,
                                        ensure_ascii=False,
                                    ),
                                }
                            ],
                        }
                    )

                # =================================================
                # SEND MCP RESULT BACK TO GEMINI
                # =================================================

                print()
                print(
                    "[Sending MCP result back to Gemini...]"
                )

                try:

                    final_interaction = (
                        gemini.interactions.create(
                            model=GEMINI_MODEL,
                            previous_interaction_id=(
                                interaction.id
                            ),
                            input=function_results,
                            tools=gemini_tools,
                            system_instruction=(
                                SYSTEM_INSTRUCTION
                            ),
                        )
                    )

                except Exception as exc:

                    print()
                    print(
                        "Gemini final response error:"
                    )

                    print(
                        type(exc).__name__
                    )

                    print(exc)

                    continue

                # =================================================
                # FINAL ANSWER
                # =================================================

                print()
                print("Assistant:")

                print(
                    final_interaction.output_text
                )

    except Exception as exc:

        print()
        print("=" * 60)
        print("MCP CLIENT ERROR")
        print("=" * 60)

        print(
            type(exc).__name__
        )

        print(exc)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    asyncio.run(main())