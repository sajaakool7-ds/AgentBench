"""Initialize the additive job tables without changing existing benchmark tables."""
from .store import PostgresStore

if __name__ == "__main__":
    PostgresStore().initialize()
    print("AgentBench job tables initialized.")
