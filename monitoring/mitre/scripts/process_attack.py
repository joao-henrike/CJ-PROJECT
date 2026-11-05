import json
import yaml
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[3]

DATA_FILE = (
    ROOT / "monitoring/mitre/data/"
    "enterprise-attack-19.2.json"
)

INVENTORY_FILE = (
    ROOT / "monitoring/mitre/inventory.yml"
)

OUTPUT_DIR = ROOT / "monitoring/mitre/output"


def load_json(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def load_yaml(path):
    with open(path, encoding="utf-8") as file:
        return yaml.safe_load(file)


def external_attack_id(obj):
    for reference in obj.get("external_references", []):
        if reference.get("source_name") == "mitre-attack":
            return reference.get("external_id")
    return None


def get_tactics(obj):
    tactics = []

    for phase in obj.get("kill_chain_phases", []):
        if phase.get("kill_chain_name") == "mitre-attack":
            tactics.append(phase.get("phase_name"))

    return tactics


def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/5] Carregando inventario...")

    inventory = load_yaml(INVENTORY_FILE)

    platforms = set(
        inventory["project"]["attack_framework"]["platforms"]
    )

    print("[2/5] Carregando base STIX...")

    bundle = load_json(DATA_FILE)

    objects = bundle.get("objects", [])

    object_index = {
        obj["id"]: obj
        for obj in objects
        if "id" in obj
    }

    print(f"Objetos STIX encontrados: {len(objects)}")

    techniques = {}
    strategies_by_technique = defaultdict(list)

    print("[3/5] Identificando tecnicas e estrategias...")

    # Identifica tecnicas e subtecnicas
    for obj in objects:

        if obj.get("type") != "attack-pattern":
            continue

        if obj.get("revoked") or obj.get("x_mitre_deprecated"):
            continue

        attack_id = external_attack_id(obj)

        if not attack_id:
            continue

        techniques[obj["id"]] = {
            "id": attack_id,
            "name": obj.get("name"),
            "description": obj.get("description", ""),
            "platforms": obj.get("x_mitre_platforms", []),
            "tactics": get_tactics(obj),
            "is_subtechnique": obj.get(
                "x_mitre_is_subtechnique", False
            ),
            "url": (
                "https://attack.mitre.org/techniques/"
                f"{attack_id.replace('.', '/')}/"
            ),
            "detection_strategies": [],
        }

    # Relaciona Detection Strategies com tecnicas
    for obj in objects:

        if obj.get("type") != "relationship":
            continue

        if obj.get("relationship_type") != "detects":
            continue

        source = object_index.get(obj.get("source_ref"))
        target_id = obj.get("target_ref")

        if (
            source
            and source.get("type") == "x-mitre-detection-strategy"
            and target_id in techniques
        ):
            strategies_by_technique[target_id].append(source)

    # Extrai Analytics e Data Components
    print("[4/5] Extraindo componentes de dados...")

    for technique_stix_id, strategies in strategies_by_technique.items():

        for strategy in strategies:

            strategy_data = {
                "id": strategy.get("external_references", [{}])[0].get(
                    "external_id"
                ),
                "name": strategy.get("name"),
                "analytics": [],
            }

            for analytic_ref in strategy.get(
                "x_mitre_analytic_refs", []
            ):

                analytic = object_index.get(analytic_ref)

                if not analytic:
                    continue

                analytic_data = {
                    "name": analytic.get("name"),
                    "log_sources": [],
                }

                for reference in analytic.get(
                    "x_mitre_log_source_references", []
                ):

                    component_ref = reference.get(
                        "x_mitre_data_component_ref"
                    )

                    component = object_index.get(component_ref)

                    if component:
                        analytic_data["log_sources"].append({
                            "data_component": component.get("name"),
                            "component_id": component.get("id"),
                            "source_name": reference.get("name"),
                            "channel": reference.get("channel"),
                        })

                strategy_data["analytics"].append(analytic_data)

            techniques[technique_stix_id][
                "detection_strategies"
            ].append(strategy_data)

    # Filtra pelas plataformas declaradas no inventario
    filtered = []

    for technique in techniques.values():

        matching_platforms = sorted(
            set(technique["platforms"]) & platforms
        )

        if not matching_platforms:
            continue

        technique["matching_platforms"] = matching_platforms

        filtered.append(technique)

    filtered.sort(key=lambda item: item["id"])

    # Exporta catalogo completo por plataforma
    print("[5/5] Gerando arquivos de saida...")

    with open(
        OUTPUT_DIR / "techniques-platform-filtered.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(filtered, file, indent=2, ensure_ascii=False)

    # Separa tecnicas com e sem estrategia de deteccao
    with_strategy = [
        item for item in filtered
        if item["detection_strategies"]
    ]

    without_strategy = [
        item for item in filtered
        if not item["detection_strategies"]
    ]

    with open(
        OUTPUT_DIR / "techniques-with-detection-strategy.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(with_strategy, file, indent=2, ensure_ascii=False)

    with open(
        OUTPUT_DIR / "techniques-without-detection-strategy.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(without_strategy, file, indent=2, ensure_ascii=False)

    print("\nProcessamento concluido.")
    print(f"Total de tecnicas filtradas: {len(filtered)}")
    print(f"Com Detection Strategy: {len(with_strategy)}")
    print(f"Sem Detection Strategy: {len(without_strategy)}")

    print(f"\nResultados em: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
