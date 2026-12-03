from datetime import datetime
import unittest
from dots_infrastructure.DataClasses import SimulatorConfiguration
from esdl.esdl_handler import EnergySystemHandler
import helics as h

from dots_infrastructure import CalculationServiceHelperFunctions
from src.Brpcalculationservice.brpcalculationservice import Brpcalculationservice
from dots_infrastructure.DataClasses import TimeStepInformation

BROKER_TEST_PORT = 23404
START_DATE_TIME = datetime(2024, 1, 1, 0, 0, 0)
SIMULATION_DURATION_IN_SECONDS = 960
TEST_ID = "test-id"

def simulator_environment_e_connection():
    return SimulatorConfiguration("EConnection", [TEST_ID], "Mock-Econnection", "127.0.0.1", BROKER_TEST_PORT, "test-id", SIMULATION_DURATION_IN_SECONDS, START_DATE_TIME, "test-host", "test-port", "test-username", "test-password", "test-database-name", h.HelicsLogLevel.DEBUG, ["PVInstallation", "EConnection"])

class Test(unittest.TestCase):

    def setUp(self):
        CalculationServiceHelperFunctions.get_simulator_configuration_from_environment = simulator_environment_e_connection
        esh = EnergySystemHandler()
        esh.load_file("test.esdl")
        self.energy_system = esh.get_energy_system()

    def test_example(self):
        print('--- Test DA dispatch ---')
        service = Brpcalculationservice()
        service.init_calculation_service(self.energy_system)
        service.model_rate = 0.5
        service.date = 2

        da_dict_res = service.day_ahead_dispatch({}, 
                                        datetime(2024,1,1),
                                        0, 
                                        TEST_ID, 
                                        self.energy_system)
        
        print('--- da_dict_res step: ', da_dict_res['brp_da_x_buy'][:])

    def test_near_real_time_dispatch(self):
        print('--- Test Near RT dispatch ---')
        service = Brpcalculationservice()
        service.init_calculation_service(self.energy_system)
        service.model_rate = 0.5
        # Get the DA results for the whole day
        da_dict_res = service.day_ahead_dispatch({}, datetime(2024,1,1),0,  TEST_ID, self.energy_system)

        for i in range(0,5):
            time_step_info = TimeStepInformation(i, 96)
            dict_res_nrt = service.near_real_time_dispatch(da_dict_res, 
                                         datetime(2024,1,1),
                                         time_step_info, 
                                         TEST_ID, 
                                         self.energy_system)
            print('--- dict_res_nrt step: ', dict_res_nrt, '\n--- time_step_info: ', time_step_info)

    def test_real_time_single_dispatch(self):
        print('--- Test RT SINGLE dispatch ---')
        service = Brpcalculationservice()
        service.init_calculation_service(self.energy_system)
        service.model_rate = 0.5
        # Get the DA results for the whole day
        da_dict_res = service.day_ahead_dispatch({}, datetime(2024,1,1),0,  TEST_ID, self.energy_system)

        for i in range(0,5):
            time_step_info = TimeStepInformation(i, 96)
            dict_res_rt_single = service.real_time_single_price_dispatch(da_dict_res, 
                                         datetime(2024,1,1),
                                         time_step_info, 
                                         TEST_ID, 
                                         self.energy_system)
            
            print('--- dict_res_rt_single step: ', dict_res_rt_single, '\n--- time_step_info: ', time_step_info)

    def test_real_time_dual_dispatch(self):
        print('--- Test RT DUAL dispatch ---')
        service = Brpcalculationservice()
        service.init_calculation_service(self.energy_system)
        service.model_rate = 0.5
        # Get the DA results for the whole day
        da_dict_res = service.day_ahead_dispatch({}, datetime(2024,1,1),0,  TEST_ID, self.energy_system)

        
        for i in range(0,5):
            dict_res_new = {'brp_da_x_buy':da_dict_res['brp_da_x_buy'],
                                    'congestion_flag': False,
                                    'dso_step': i}
            time_step_info = TimeStepInformation(i, 96)
            dict_res_rt_dual = service.real_time_new_price_dispatch(dict_res_new, 
                                         datetime(2024,1,1),
                                         time_step_info, 
                                         TEST_ID, 
                                         self.energy_system)
            
            print('--- dict_res_rt_dual step: ', dict_res_rt_dual, '\n--- time_step_info: ', time_step_info)

if __name__ == '__main__':
    unittest.main()
