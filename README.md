# BRP calculation service

This calculation services includes the BRP day-ahead, near-real-time, and real-time EV dispatch models. The service publishes interval-level values from the existing BRP optimization model in `src/model/BRP.py`.

## Calculations

| Calculation | Purpose | Inputs | Outputs |
|---|---|---|---|
| `day_ahead_dispatch` | Solve the day-ahead schedule and publish the traded amount for the whole next day. | Price scenario and EV data. | `brp_da_x_buy` |
| `near_real_time_dispatch` | Re-optimize for near-RT scenarios using the RT energy history and scheduled volume. | `brp_da_x_buy` | `near_rt_surplus`, `near_rt_shortage`, `near_rt_energy`, `buy_nrt_brp` |
| `real_time_single_price_dispatch` | Calculate the single-price RT result. | `brp_da_x_buy` | `rt_single_surplus`, `rt_single_shortage`, `rt_single_energy`, `rt_single_buy`, `rt_single_e_prev` |
| `real_time_new_price_dispatch` | Calculate the dual-price RT result. | `brp_da_x_buy`, `congestion_flag`, `dso_step` | `rt_dual_surplus`, `rt_dual_shortage`, `rt_dual_energy`, `rt_dual_buy`, `rt_dual_e_prev` |

Simulation run for each time step while lood-ahead with the default single-pricing mechanism. The near-RT result will be sent to DSO for check the congestion issue. The selection of single-price or  dual-price depends on the congestion flag shared by DSO. `DSO_step` is used to ensure the BRP model in RT use the result from the right step. `previous_energy` and `previous_energy_dual` is used internally within the BRP service to update the VB energy from the previous step to the current step.

## Data and configuration

The model reads `src/model/input/data_combine_15p_with_imb_vol_and_new_reg_states.csv`, `src/model/input/VB_data.csv`, and day-specific scenario pickle files under `src/model/output/scenarios/`. The current simulation selects day 2, BRP allocation rate 0.75, and charging efficiency 0.9 in `init_calculation_service` as default; update those parameters for a different case. The service image needs the Gurobi Python package and a valid Gurobi license.
