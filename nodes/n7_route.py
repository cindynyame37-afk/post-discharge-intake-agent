"""N7 Route (disposable).

Input: list of fired flags. Output: "nurse_now" if any flag fired, else "coordinator_same_day".
(The glue sends unclear or incomplete cases to "coordinator_queue" before this node.)"""



def route(flags):
    return "nurse_now" if flags else "coordinator_same_day"
