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
from Brpcalculationservice.brpcalculationservice_base import BrpcalculationserviceBase

class Brpcalculationservice(BrpcalculationserviceBase):

    def init_calculation_service(self, energy_system: esdl.EnergySystem):
        super().init_calculation_service(energy_system)
        LOGGER.info("init calculation service")
        for esdl_id in self.simulator_configuration.esdl_ids:
            LOGGER.info(f"Example of iterating over esdl ids: {esdl_id}")

        self.brp = BRP()
        LOGGER.info("init calculation service")
        for esdl_id in self.simulator_configuration.esdl_ids:
            LOGGER.info(f"Example of iterating over esdl ids: {esdl_id}")

        # One state history per ESDL entity
        self.previous_energy = {}
        self.previous_energy_dual = {}
        self.single_last_step = {}
        self.nEV_group = 2
        # self.self.previous_energy = {}
        config = self.simulator_configuration
        self.date = config.start_time.timetuple().tm_yday
        print('------------start date: ', self.date, config.start_time)
        self.model_rate = 0.75 # BRP-BSP resource allocation ratios (BRP)
        self.nuy = 0.9 # charging efficiency
        out_file = Path(__file__).resolve().parent.parent / "model" / "output" / f"scenarios/scenarios_day_{self.date}.pkl"
        with open(out_file, 'rb') as handle:
            scenario_day = pickle.load(handle)
        self.dict_scenarios = scenario_day['dict_scenarios']
        self.dict_scenarios_near_rt = scenario_day['dict_scenarios_near_rt']
        self.data_dict = self.brp.get_data_dict_update_day_rate(self.date, self.model_rate)
        # Get the DA results for the whole day
        self.da_results = self.brp.get_result_DA_day(self.dict_scenarios, self.data_dict, self.date, self.nuy, self.model_rate)
        self.da_schedule = list(self.da_results[self.date]["x_buy"])
        E0 = float(self.data_dict[self.date]["EV_agg_min"][0])
        
        for esdl_id in self.simulator_configuration.esdl_ids:
            self.previous_energy[esdl_id] = [E0]
            self.previous_energy_dual[esdl_id] = [E0]
            self.single_last_step[esdl_id] = -1
            print(f"----Initialized previous_energy_dual for {esdl_id}: {self.previous_energy_dual[esdl_id]}")

    def day_ahead_dispatch(self, param_dict: dict, simulation_time: datetime, time_step_number: TimeStepInformation, esdl_id: EsdlId, energy_system: EnergySystem):
        step = int(time_step_number.current_time_step_number)-1
        print(f"----DA results for step {time_step_number}: {self.da_results[self.date]['x_buy'][step]}")
        self.influx_connector.set_time_step_data_point(esdl_id, "brp_da_x_buy", simulation_time, self.da_results[self.date]['x_buy'][step]*self.nEV_group)
        return {'brp_da_x_buy': self.da_results[self.date]['x_buy']*self.nEV_group}
    
    def near_real_time_dispatch(self, param_dict : dict, simulation_time : datetime, time_step_number : TimeStepInformation, esdl_id : EsdlId, energy_system : EnergySystem):
        step = int(time_step_number.current_time_step_number)-1
        history = self.previous_energy_dual[esdl_id]
        print(f"----Near-RT dispatch for step {step}, time_step_number: {time_step_number}, len(history): {len(history)}")
        da_res = self.da_results[self.date]['x_buy'] 
        e_prev = history
        result = self.brp.get_result_near_RT_without_risk_BRP_single_price_step(self.data_dict, 
                                                          da_res, 
                                                          self.dict_scenarios_near_rt,
                                                          step, 
                                                          self.date, 
                                                          e_prev, # This list contains the value under single price (if not congestion) and under dual price (if congestion)
                                                          self.model_rate)

        self.influx_connector.set_time_step_data_point(esdl_id, "near_rt_surplus", simulation_time, result["delta_surplus_rt"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "near_rt_shortage", simulation_time, result["delta_shortage_rt"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "near_rt_energy", simulation_time, result["e_ev"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "buy_nrt_brp", simulation_time, result["buy_rt"][0]*self.nEV_group)

        return {"near_rt_surplus": float(result["delta_surplus_rt"][0])*self.nEV_group,
                "near_rt_shortage": float(result["delta_shortage_rt"][0])*self.nEV_group,
                "near_rt_energy": float(result["e_ev"][0])*self.nEV_group,
                "buy_nrt_brp": float(result["buy_rt"][0])*self.nEV_group}

    def real_time_single_price_dispatch(self, param_dict : dict, simulation_time : datetime, time_step_number : TimeStepInformation, esdl_id : EsdlId, energy_system : EnergySystem):
        # For original single pricing, no impact of previous energy from dual pricing on the current single pricing calculation
        step = int(time_step_number.current_time_step_number)-1
        # if step <= self.single_last_step[esdl_id] - 1:
        #     raise RuntimeError(f"Single-price state not ready for step {step}")

        da_res = self.da_results[self.date]['x_buy']
        
        e_prev = self.previous_energy[esdl_id] #get_vector_param_with_name(param_dict, "rt_single_e_prev")
        print(f"----real_time_single_price_dispatch result in step: {step}: da_res {da_res[step]}, e_prev {e_prev}")
        result = self.brp.get_result_RT_BRP_single_price_step(self.data_dict, 
                                                            da_res, 
                                                            self.dict_scenarios_near_rt,
                                                            step, 
                                                            self.date, 
                                                            e_prev,
                                                            self.model_rate)

        self.previous_energy[esdl_id].append(float(result["e_prev"]))
        # self.single_last_step[esdl_id] = step

        self.influx_connector.set_time_step_data_point(esdl_id, "rt_single_surplus", simulation_time, result["delta_surplus_rt"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "rt_single_shortage", simulation_time, result["delta_shortage_rt"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "rt_single_energy", simulation_time, result["e_ev"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "rt_single_buy", simulation_time, result["buy_rt"][0]*self.nEV_group)
        
        return {"rt_single_surplus": float(result["delta_surplus_rt"][0])*self.nEV_group,
                "rt_single_shortage": float(result["delta_shortage_rt"][0])*self.nEV_group,
                "rt_single_energy": float(result["e_ev"][0])*self.nEV_group,
                "rt_single_buy": float(result["buy_rt"][0])*self.nEV_group,
                "rt_single_e_prev": float(result["e_prev"])}

    def real_time_new_price_dispatch(self, param_dict : dict, simulation_time : datetime, time_step_number : TimeStepInformation, esdl_id : EsdlId, energy_system : EnergySystem):
        step = int(time_step_number.current_time_step_number)-1
        dso_step = get_vector_param_with_name(param_dict, "dso_step")[0]
        congestion_flag = get_single_param_with_name(param_dict, "congestion_flag") 
        da_res = self.da_results[self.date]['x_buy'] #get_vector_param_with_name(param_dict, "brp_da_x_buy")[0] # from DA dispatch calculation

        history = self.previous_energy_dual[esdl_id]
        print(f"----STEP: {step}, DSO step {dso_step}: congestion_flag {congestion_flag}, len len(self.previous_energy_dual[esdl_id]): {len(self.previous_energy_dual[esdl_id])}")
                
        # if not step <= len(history):
        #     raise RuntimeError(f"Expected DOTs step {len(history)} for {esdl_id}, received {step+1}")
        e_prev = self.previous_energy_dual[esdl_id] #get_vector_param_with_name(param_dict, "rt_dual_e_prev")
        if congestion_flag == True:
            result = self.brp.get_result_RT_BRP_dual_price_step(self.data_dict, 
                                                                da_res, 
                                                                self.dict_scenarios_near_rt,
                                                                step, 
                                                                self.date, 
                                                                e_prev,
                                                                self.model_rate)
            pricing = 'dual'
        else:
            result = self.brp.get_result_RT_BRP_single_price_step(self.data_dict, 
                                                                da_res, 
                                                                self.dict_scenarios_near_rt,
                                                                step, 
                                                                self.date, 
                                                                e_prev,
                                                                self.model_rate)
            pricing = 'single'

        self.previous_energy_dual[esdl_id].append(float(result["e_prev"])) # [esdl_id]

        LOGGER.info("BRP RT step=%s, DSO_step=%s, pricing=%s, ""E_previous=%.6f, E_next=%.6f", step, dso_step, pricing, e_prev[-1], result["e_prev"])
        print(f"----dual results for step {step}: {result}")
        
        self.influx_connector.set_time_step_data_point(esdl_id, "rt_dual_surplus", simulation_time, result["delta_surplus_rt"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "rt_dual_shortage", simulation_time, result["delta_shortage_rt"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "rt_dual_energy", simulation_time, result["e_ev"][0]*self.nEV_group)
        self.influx_connector.set_time_step_data_point(esdl_id, "rt_dual_buy", simulation_time, result["buy_rt"][0]*self.nEV_group)
        
        return {"rt_dual_surplus": float(result["delta_surplus_rt"][0])*self.nEV_group,
                "rt_dual_shortage": float(result["delta_shortage_rt"][0])*self.nEV_group,
                "rt_dual_energy": float(result["e_ev"][0])*self.nEV_group,
                "rt_dual_buy": float(result["buy_rt"][0])*self.nEV_group,
                "rt_dual_e_prev": float(result["e_prev"])}
    
if __name__ == "__main__":

    helics_simulation_executor = Brpcalculationservice()
    helics_simulation_executor.start_simulation()
    helics_simulation_executor.stop_simulation()
