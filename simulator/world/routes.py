"""Vehicle route definition and validation module for DigitalTwin.ai."""

from typing import List, Dict, Set
from simulator.world.models import RouteDefinition, FactoryDefinition, StationDefinition
from simulator.world.topology import SimulatorTopologyAdapter


class InvalidRouteError(Exception):
    """Raised when a vehicle route specification is invalid."""
    pass


class RouteValidator:
    """Validates static vehicle variant route definitions against plant topology."""

    @staticmethod
    def validate_route(
        route: RouteDefinition, factory: FactoryDefinition, topology: SimulatorTopologyAdapter
    ) -> None:
        """Run full validation suite on a single vehicle route definition."""
        # 1. Entry station validation
        if route.entry_station_id not in factory.entry_station_ids:
            raise InvalidRouteError(
                f"Route '{route.route_id}' entry station '{route.entry_station_id}' "
                f"is not in declared factory entry stations: {factory.entry_station_ids}"
            )
        if route.station_sequence[0] != route.entry_station_id:
            raise InvalidRouteError(
                f"Route '{route.route_id}' station_sequence start '{route.station_sequence[0]}' "
                f"does not match declared entry station '{route.entry_station_id}'"
            )

        # 2. Exit station validation
        if route.exit_station_id not in factory.exit_station_ids:
            raise InvalidRouteError(
                f"Route '{route.route_id}' exit station '{route.exit_station_id}' "
                f"is not in declared factory exit stations: {factory.exit_station_ids}"
            )
        if route.station_sequence[-1] != route.exit_station_id:
            raise InvalidRouteError(
                f"Route '{route.route_id}' station_sequence end '{route.station_sequence[-1]}' "
                f"does not match declared exit station '{route.exit_station_id}'"
            )

        # 3. Station existence & edge connectivity validation
        for i in range(len(route.station_sequence)):
            curr_id = route.station_sequence[i]
            if not topology.has_station(curr_id):
                raise InvalidRouteError(
                    f"Route '{route.route_id}' references unknown station '{curr_id}'"
                )

            # Check variant permission
            station = topology.get_station(curr_id)
            if station.allowed_vehicle_variants and "*" not in station.allowed_vehicle_variants:
                if route.variant_id not in station.allowed_vehicle_variants:
                    raise InvalidRouteError(
                        f"Station '{curr_id}' does not allow vehicle variant '{route.variant_id}' "
                        f"(Allowed: {station.allowed_vehicle_variants})"
                    )

            # Check consecutive edge connection
            if i < len(route.station_sequence) - 1:
                next_id = route.station_sequence[i + 1]
                if not topology.has_station(next_id):
                    raise InvalidRouteError(
                        f"Route '{route.route_id}' references unknown station '{next_id}'"
                    )
                successors = topology.successor_ids(curr_id)
                if next_id not in successors:
                    raise InvalidRouteError(
                        f"Route '{route.route_id}' specifies invalid route step '{curr_id}' -> '{next_id}'. "
                        f"No directed topology edge connects '{curr_id}' to '{next_id}' (Direct successors: {successors})."
                    )

            # 4. Feeder sub-assembly check: A main chassis route must not traverse a pure sub-assembly feeder station
            if station.is_subassembly_feeder:
                raise InvalidRouteError(
                    f"Route '{route.route_id}' for vehicle variant '{route.variant_id}' includes station '{curr_id}', "
                    "which is marked as a feeder sub-assembly station (is_subassembly_feeder=True). "
                    "Main vehicle chassis routes must traverse main line stations."
                )

    @staticmethod
    def validate_all_routes(factory: FactoryDefinition, topology: SimulatorTopologyAdapter) -> None:
        """Validate all route definitions in factory configuration."""
        for route in factory.routes:
            RouteValidator.validate_route(route, factory, topology)
