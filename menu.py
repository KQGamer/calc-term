# menu.py
# -------
# Main calculator menu loop.
# All mode functions are passed in as parameters from main.py.

def run(
        add_mode,
        subtract_mode,
        multiply_mode,
        divide_mode,
        power_mode,
        nth_root_mode,
        percent_mode,
        polynomial_equation,
        expression_calculator,
        random_integer_mode,
        simultaneous_equation,
        polynomial_inequality,
        verify_mode,
        ratio_mode,
        complex_mode,
        base_n_mode,
        vector_mode,
        matrix_mode,
        distribution_mode,
        speed_test_mode
):
    #Main calculator loop (run until user chooses to exit)
    while True:
        #--- Print the calculator menu ---
        print("-"*32)
        print(" Calculator - by Kayden Do")
        print("-"*32)
        print("1. Addition")
        print("2. Subtraction")
        print("3. Multiplication")
        print("4. Division")
        print("5. Power")
        print("6. N-th Root")
        print("7. Percent")
        print("8. Polynomial Equation")
        print("9. Expression Mode")
        print("10. Random Interger Mode")
        print("11. Simultaneous Equation")
        print("12. Polynomial Inequality")
        print("13. Verify")
        print("14. Ratio")
        print("15. Complex")
        print("16. Base-N")
        print("17. Vector")
        print("18. Matrix")
        print("19. Distribution")
        print("20. Math Speed Test")
        print("0. Exit")
        print("-"*32)
    
        #--- Valid menu options (as strings to match input()) ---
        VALID_CHOICES={'0','1','2','3','4','5','6','7','8','9','10'
                       ,'11','12','13','14','15','16','17','18','19','20'}
        choice = input("Choose an option: ").strip()
        
        #Reject invalid menu selection early
        if choice not in VALID_CHOICES:
            print ("Error: Invalid choice")
            continue
        
        #Exit program
        if choice == "0":
            print('Goodbye!')
            break
        
        #--- Special modes with custom input ---
        # Mode 6: N-th root
        if choice == "6":
            nth_root_mode()
            continue
    
        #Mode 8: Polynomial equation mode
        if choice == "8":
            polynomial_equation()
            continue
        
        #Mode 9: Expression calculator mode
        if choice == "9":
            expression_calculator()
            continue
        
        #Mode 10: Random interger mode
        if choice == "10":
            random_integer_mode()
            continue
    
        #Mode 11: Simultaneous Equation
        if choice == "11":
            simultaneous_equation()
            continue
        
        #Mode 12: Polynomial inequality mode
        if choice == "12":
            polynomial_inequality()
            continue
    
        #Mode 13: Verify mode
        if choice == "13":
            verify_mode()
            continue
    
        #Mode 14: Ratio mode
        if choice == "14":
            ratio_mode()
            continue
        
        #Mode 15: Complex mode
        if choice == "15":
            complex_mode()
            continue
    
        #Mode 16: Base-N mode
        if choice == "16":
            base_n_mode()
            continue

        #Mode 17: Vector
        if choice == "17":
            vector_mode()
            continue

        #Mode 18: Matrix
        if choice == "18":
            matrix_mode()
            continue

        #Mode 19: Distribution
        if choice == "19":
            distribution_mode()
            continue

        #Mode 20: Math Speed Test
        if choice == "20":
            speed_test_mode()
            continue
    
        #--- Basic operation modes with loop ---
        if choice == "1":
            add_mode()
        elif choice == "2":
            subtract_mode()
        elif choice == "3":
            multiply_mode()
        elif choice == "4":
            divide_mode()
        elif choice == "5":
            power_mode()
        elif choice == "7":
            percent_mode()
        
