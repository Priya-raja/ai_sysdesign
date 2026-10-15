import time, redis, hashlib, json, functools

def retry_decorator(max_retries=3, delay=1):
    """A decorator to retry a function call with exponential backoff."""
    
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            retries = 0
            while retries < max_retries:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    print(f"Attempt {retries + 1} failed: {e}")
                    retries += 1
                    time.sleep(delay * (2 ** retries))  # Exponential backoff
            raise Exception(f"Function {func.__name__} failed after {max_retries} attempts.")
        return wrapper
    return decorator


@retry_decorator(max_retries=3, delay=1)
def unreliable_function():
    if time.time() % 2:
        raise Exception("Failed due to some reason!")
    print("Function executed successfully!")

unreliable_function()    