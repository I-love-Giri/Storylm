from langchain_core.prompts import ChatPromptTemplate
import time


class LangModel:

    def __init__(self, client):
        self.client = client

    def generate(self, system_promt, human_prompt, args):

        max_attempt = 3
        wait_times = [15, 30, 60]

        prompt = ChatPromptTemplate.from_messages(
            [("system", system_promt), ("human", human_prompt)],
        )

        for attempt in range(1, max_attempt + 1):
            try:
                chain = prompt | self.client
                response = chain.invoke(args)
                return response.content
            except Exception as error:

                print(f"Attempt {attempt} failed: {error}")

                if attempt < max_attempt:
                    wait_seconds = wait_times[attempt - 1]
                    print(f"Retrying in {wait_seconds} seconds...")
                    time.sleep(wait_seconds)
                else:
                    raise RuntimeError(
                        "Could not generate the chapter after 3 attempts."
                    ) from error
