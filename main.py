# ================================================================
# MODE IMPORTS
# ================================================================

#Addition
from modes.mode1.ui_menu_mode1 import add_mode

#Subtraction
from modes.mode2.ui_menu_mode2 import subtract_mode

#Multiplication
from modes.mode3.ui_menu_mode3 import multiply_mode

#Division
from modes.mode4.ui_menu_mode4 import divide_mode

#Power
from modes.mode5.ui_menu_mode5 import power_mode

#N-th root
from modes.mode6.ui_menu_mode6 import nth_root_mode

#Percent
from modes.mode7.ui_menu_mode7 import percent_mode

#Polynomial Equation (Degree 1 - 4)
from modes.mode8.ui_menu_mode8 import poly_eqn

#Expression Calculator
from modes.mode9.ui_menu import expression_calculator

#Random Interger Number
from modes.mode10.ui_menu_mode10 import ran_int_mode

#Simultaneous Equation (2 - 4 Variables)
from modes.mode11.ui_menu_mode11 import simul_eqn_mode

#Polynomial Inequality (Degree 2 - 4)
from modes.mode12.ui_menu_mode12 import poly_ineq_mode

#Verify Mode
from modes.mode13.ui_menu_mode13 import verify_mode

#Ratio
from modes.mode14.ui_menu_mode14 import ratio_mode

#Complex
from modes.mode15.complex_ui import complex_mode

#Base-N
from modes.mode16.base_n_ui import base_n_mode

#Vector
from modes.mode17.vector_ui import vector_mode

#Matrix
from modes.mode18.matrix_ui import matrix_mode

#Distribution
from modes.mode19.dist_ui import distribution_mode

#Math Speed Test
from modes.mode20.speed_ui import speed_test_mode

from menu import run
run(
    #Mode 1 - 5
    add_mode, subtract_mode, multiply_mode, divide_mode, power_mode,
    #Mode 6 - 10
    nth_root_mode, percent_mode, poly_eqn, expression_calculator, ran_int_mode,
    #Mode 11 - 15
    simul_eqn_mode, poly_ineq_mode, verify_mode, ratio_mode, complex_mode,
    #Mode 16 - 20
    base_n_mode, vector_mode, matrix_mode, distribution_mode, speed_test_mode
)