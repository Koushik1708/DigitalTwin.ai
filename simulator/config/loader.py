"""Factory configuration loader module for DigitalTwin.ai."""

import json
from pathlib import Path
from typing import Union, Dict, Any

from pydantic import ValidationError

from simulator.world.models import FactoryDefinition
from simulator.world.topology import SimulatorTopologyAdapter
from simulator.world.validation import TopologyValidator, TopologyValidationError
from simulator.world.routes import RouteValidator, InvalidRouteError
from simulator.world.factory import SimulatorWorldModel


class FactoryConfigError(Exception):
    """Raised when factory configuration file loading or schema validation fails."""
    pass


class FactoryConfigLoader:
    """Loads, validates, and initializes the static SimulatorWorldModel from JSON configuration files."""

    @staticmethod
    def load_from_file(file_path: Union[str, Path]) -> SimulatorWorldModel:
        """Load factory configuration from a JSON file path and perform strict schema and topology validation."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Factory configuration file not found at '{path.absolute()}'")

        try:
            with open(path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
        except json.JSONDecodeError as e:
            raise FactoryConfigError(f"Malformed JSON in factory configuration file '{path.name}': {e}") from e

        return FactoryConfigLoader.load_from_dict(raw_data)

    @staticmethod
    def load_from_dict(raw_data: Dict[str, Any]) -> SimulatorWorldModel:
        """Perform Pydantic schema validation, topology validation, and route validation on raw dictionary data."""
        # 1. Strict Pydantic v2 schema & type validation
        try:
            factory_def = FactoryDefinition.model_validate(raw_data)
        except ValidationError as e:
            raise FactoryConfigError(f"Factory configuration schema validation failed:\n{e}") from e

        # 2. Build internal topology adapter
        topology = SimulatorTopologyAdapter(factory_def)

        # 3. Deterministic Topology Graph Validation (DAG, zone direction, reachability, uniqueness)
        try:
            TopologyValidator.validate_factory_definition(factory_def, topology)
        except TopologyValidationError as e:
            raise FactoryConfigError(f"Factory topology validation failed: {e}") from e

        # 4. Deterministic Route Validation (entry, exit, connectivity, sub-assembly rules)
        try:
            RouteValidator.validate_all_routes(factory_def, topology)
        except InvalidRouteError as e:
            raise FactoryConfigError(f"Vehicle route validation failed: {e}") from e

        # 5. Return immutable static world model
        return SimulatorWorldModel(factory_def, topology)

    @staticmethod
    def get_canonical_factory_path() -> Path:
        """Return absolute path to canonical 40-station factory.json configuration file."""
        return Path(__file__).parent / "factory.json"

    @staticmethod
    def load_canonical_world_model() -> SimulatorWorldModel:
        """Convenience loader for canonical 40-station factory.json world model."""
        return FactoryConfigLoader.load_from_file(FactoryConfigLoader.get_canonical_factory_path())
