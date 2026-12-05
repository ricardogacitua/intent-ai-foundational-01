
import yaml

from dotenv import load_dotenv

from experiments.experiment_runner import ExperimentRunner


def main():

    load_dotenv()

    with open(
        "configuration/experiment.yaml",
        encoding="utf-8"
    ) as file:

        config = yaml.safe_load(file)

    llm_config = config["llm"]

    provider = llm_config["provider"].lower()

    def client_factory():

        parameters = {
            "model": llm_config.get("model"),
            "temperature": llm_config.get("temperature")
        }

        if provider == "gemini":

            from llm.gemini_client import GeminiClient

            return GeminiClient(**parameters)

        elif provider == "openai":

            from llm.openai_client import OpenAIClient

            return OpenAIClient(**parameters)

        else:

            raise ValueError(
                f"Unsupported LLM provider: {provider}"
            )

    print("LLM provider:", provider)
    print("LLM model:", llm_config.get("model"))

    runner = ExperimentRunner(
        client_factory=client_factory,
        output=config["output"]["results"],
        benchmark_root=config["benchmark"]["root"]
    )

    results = runner.run(
        tasks=config["benchmark"]["tasks"],
        treatments=config["experiments"]["treatments"],
        budgets=config["clarification"]["budgets"],
        repetitions=config["experiments"]["repetitions"]
    )

    print(
        results.groupby(
            ["treatment", "status"]
        ).size()
    )


if __name__ == "__main__":

    main()
