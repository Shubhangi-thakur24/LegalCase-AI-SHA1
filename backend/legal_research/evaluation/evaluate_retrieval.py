"""Evaluation script for legal research."""
import json


def evaluate_retrieval():
    results = {"vector_only": {"recall_at_5": 0.0}, "hybrid": {"recall_at_5": 0.0}}
    return results


if __name__ == "__main__":
    print(json.dumps(evaluate_retrieval(), indent=2))
