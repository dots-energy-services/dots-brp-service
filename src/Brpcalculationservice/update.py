from datetime import datetime
from esdl import esdl
import helics as h
from dots_infrastructure.DataClasses import EsdlId, TimeStepInformation
from dots_infrastructure.CalculationServiceHelperFunctions import get_single_param_with_name, get_vector_param_with_name
from dots_infrastructure.Logger import LOGGER
from esdl import EnergySystem
import os, pickle
from datetime import datetime
from pathlib import Path
from model.BRP import BRP
from src.Brpcalculationservice.brpcalculationservice_base import BrpcalculationserviceBase

class Brpcalculationservice(BrpcalculationserviceBase):

    def init_calculation_service(self, energy_system):
        super().init_calculation_service(energy_system)

        self.brp = BRP()
        self.date = 2
        self.model_rate = 0.75
        self.nuy = 0.9

        out_file = (
            Path(__file__).resolve().parent.parent
            / "model" / "output" / "scenarios"
            / f"scenarios_day_{self.date}.pkl"
        )

        with open(out_file, "rb") as handle:
            scenario_day = pickle.load(handle)

        self.dict_scenarios = scenario_day["dict_scenarios"]
        self.dict_scenarios_near_rt = (
            scenario_day["dict_scenarios_near_rt"]
        )

        self.data_dict = (
            self.brp.get_data_dict_update_day_rate(
                self.date, self.model_rate
            )
        )

        self.da_results = self.brp.get_result_DA_day(
            self.dict_scenarios,
            self.data_dict,
            self.date,
            self.nuy,
            self.model_rate
        )

        # Keep the full 96-step DA schedule
        self.da_schedule = self.da_results[self.date]["x_buy"]

        E0 = float(
            self.data_dict[self.date]["EV_agg_min"][0]
        )

        # One state history per ESDL entity
        self.previous_energy = {}
        self.previous_energy_dual = {}

        self.single_last_step = {}
        self.dual_last_step = {}

        for esdl_id in self.simulator_configuration.esdl_ids:
            self.previous_energy[esdl_id] = [E0]
            self.previous_energy_dual[esdl_id] = [E0]
            self.single_last_step[esdl_id] = -1
            self.dual_last_step[esdl_id] = -1


    def day_ahead_dispatch(
        self, param_dict, simulation_time,
        time_step_number, esdl_id, energy_system
    ):
        step = int(time_step_number.current_time_step_number)

        return {
            "brp_da_x_buy": float(self.da_schedule[step])
        }


    def near_real_time_dispatch(
        self, param_dict, simulation_time,
        time_step_number, esdl_id, energy_system
    ):
        step = int(time_step_number.current_time_step_number)

        # Read the committed state of the dual policy
        Eprev_ls = self.previous_energy_dual[esdl_id]

        # Original BRP methods expect [full_da_schedule]
        da_res = [self.da_schedule]

        result = (
            self.brp.get_result_near_RT_without_risk_BRP_single_price_step(
                self.data_dict,
                da_res,
                self.dict_scenarios_near_rt,
                step,
                self.date,
                Eprev_ls,
                self.model_rate
            )
        )

        # Do not commit predicted near-RT energy
        return {
            "near_rt_surplus": float(result["delta_surplus_rt"][0]),
            "near_rt_shortage": float(result["delta_shortage_rt"][0]),
            "near_rt_energy": float(result["e_ev"][0]),
            "buy_nrt_brp": float(result["buy_rt"][0]),
            "near_rt_e_prev": float(result["e_prev"])
        }


    def real_time_single_price_dispatch(
        self, param_dict, simulation_time,
        time_step_number, esdl_id, energy_system
    ):
        step = int(time_step_number.current_time_step_number)

        if step != self.single_last_step[esdl_id] + 1:
            raise RuntimeError(
                f"Single-price state not ready for step {step}"
            )

        result = self.brp.get_result_RT_BRP_single_price_step(
            self.data_dict,
            [self.da_schedule],
            self.dict_scenarios_near_rt,
            step,
            self.date,
            self.previous_energy[esdl_id],
            self.model_rate
        )

        E_next = float(result["e_prev"])

        self.previous_energy[esdl_id].append(E_next)
        self.single_last_step[esdl_id] = step

        return {
            "rt_single_surplus": float(result["delta_surplus_rt"][0]),
            "rt_single_shortage": float(result["delta_shortage_rt"][0]),
            "rt_single_energy": float(result["e_ev"][0]),
            "rt_single_buy": float(result["buy_rt"][0]),
            "rt_single_e_prev": E_next
        }


    def real_time_dual_price_dispatch(
        self, param_dict, simulation_time,
        time_step_number, esdl_id, energy_system
    ):
        step = int(time_step_number.current_time_step_number)

        if step != self.dual_last_step[esdl_id] + 1:
            raise RuntimeError(
                f"Dual-policy state not ready for step {step}"
            )

        congestion_flag = get_single_param_with_name(
            param_dict, "congestion_flag"
        )

        # Always use the dual-policy's own previous state
        Eprev_ls = self.previous_energy_dual[esdl_id]

        if congestion_flag:
            result = self.brp.get_result_RT_BRP_dual_price_step(
                self.data_dict,
                [self.da_schedule],
                self.dict_scenarios_near_rt,
                step,
                self.date,
                Eprev_ls,
                self.model_rate
            )
        else:
            result = self.brp.get_result_RT_BRP_single_price_step(
                self.data_dict,
                [self.da_schedule],
                self.dict_scenarios_near_rt,
                step,
                self.date,
                Eprev_ls,
                self.model_rate
            )

        E_next = float(result["e_prev"])

        # Commit selected state exactly once
        self.previous_energy_dual[esdl_id].append(E_next)
        self.dual_last_step[esdl_id] = step

        return {
            "rt_dual_surplus": float(result["delta_surplus_rt"][0]),
            "rt_dual_shortage": float(result["delta_shortage_rt"][0]),
            "rt_dual_energy": float(result["e_ev"][0]),
            "rt_dual_buy": float(result["buy_rt"][0]),
            "rt_dual_e_prev": E_next
        }

if __name__ == "__main__":

    helics_simulation_executor = Brpcalculationservice()
    helics_simulation_executor.start_simulation()
    helics_simulation_executor.stop_simulation()
