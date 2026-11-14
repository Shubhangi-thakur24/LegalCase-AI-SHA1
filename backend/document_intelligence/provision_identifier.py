"""Identify legal provisions in documents."""

import re


class ProvisionIdentifier:
    """Identify and extract legal provisions."""

    def identify(self, text: str) -> list[dict]:
        if not text:
            return []

        provisions = []

        # IPC/CrPC/BNS references
        ipc_pattern = r'Section\s+(\d+[A-Za-z]*)\b.*?(IPC|Indian Penal Code|BNS|Bharatiya Nyaya Sanhita)'
        for match in re.finditer(ipc_pattern, text, re.IGNORECASE | re.DOTALL):
            provisions.append({
                "provision_type": "criminal",
                "text": match.group(),
                "citation": f"Section {match.group(1)}",
                "relevance_score": 0.8,
            })

        # CPC references
        cpc_pattern = r'Order\s+([A-Za-z0-9\s]+).*?(CPC|Civil Procedure Code)'
        for match in re.finditer(cpc_pattern, text, re.IGNORECASE | re.DOTALL):
            provisions.append({
                "provision_type": "civil_procedure",
                "text": match.group(),
                "citation": f"Order {match.group(1)}",
                "relevance_score": 0.75,
            })

        # Constitution
        const_pattern = r'Article\s+(\d+[A-Za-z]*)\b.*?(Constitution)'
        for match in re.finditer(const_pattern, text, re.IGNORECASE | re.DOTALL):
            provisions.append({
                "provision_type": "constitutional",
                "text": match.group(),
                "citation": f"Article {match.group(1)}",
                "relevance_score": 0.85,
            })

        return provisions
