"""Run:  python main.py            (all dummy cases)
         python main.py --file invoice.pdf   (real Member 3 output + no Members 1 and 2 yet)
"""
import sys

from dummy_data import CASES
from report import analyse

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--file":
        from member3 import analyse_document   # save Member 3's code as member3.py
        result = analyse("doc_001", [analyse_document(sys.argv[2], "doc_001")])
        print(result["report"])
    else:
        for name, outputs in CASES.items():
            result = analyse("doc_001", outputs)
            print(f"\n===== CASE: {name} =====\n{result['report']}")
            print("LLM failures:", result["llm_failures"] or "none")
