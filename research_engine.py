
import re

RESEARCH_FILE = "research_data.txt"


def search_research(keywords):

    try:
        with open(RESEARCH_FILE, "r", encoding="utf-8") as file:
            content = file.read()

        # Split documentation into sections
        sections = re.split(r"\n#{1,3}\s+", content)

        results = []

        for section in sections:

            section_lower = section.lower()
            score = 0

            for keyword in keywords:
                keyword = keyword.lower().strip()

                if not keyword:
                    continue

                # Match complete words instead of partial words
                pattern = r"\b" + re.escape(keyword) + r"\b"

                matches = re.findall(pattern, section_lower)
                score += len(matches)

            # Keep only sections with meaningful matches
            if score >= 2:
                results.append((score, section.strip()))

        # Sort by relevance
        results.sort(key=lambda item: item[0], reverse=True)

        return results[:3]

    except FileNotFoundError:
        print("Research file not found!")
        return []


if __name__ == "__main__":

    print("\n================================")
    print(" SENTINELOPS RESEARCH ENGINE")
    print("================================")

    keyword_input = input(
        "Enter keywords separated by commas: "
    )

    keywords = [
        word.strip()
        for word in keyword_input.split(",")
        if word.strip()
    ]

    results = search_research(keywords)

    if results:

        print("\nMost relevant documentation:")

        for index, (score, result) in enumerate(results, 1):

            print(f"\n--- Result {index} ---")
            print("Relevance Score:", score)
            print(result[:1000])

    else:
        print("\nNo relevant documentation found.")

