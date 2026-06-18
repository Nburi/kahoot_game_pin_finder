try:
    import asyncio
    import datetime
    import aiohttp
    import random

    from rich.console import Console
    from rich.align import Align
    from rich.panel import Panel
    from rich.columns import Columns

except ImportError as e:
    print(f"Some libaries are not installed. Please run 'pip install {e.name}' to install the missing library.")

### CONFIG ###
VERSION = "1.0.0"
URL = "https://kahoot.it/reserve/session/"
MINUTES_TO_EXPIRED = 10
NUM_THREADS = 50

EXIT_ON_EXCEPTION = False

### GLOBALS ###
console = Console()
responses = []
valid_pins = []


# stats
checked_pins = 0  


### INIT ###
console.print(Align.center(Panel("Kahoot Game Pin Finder", subtitle=f"v{VERSION}", style="bold green")))

### HELPERS ###
class Response:
    def __init__(self, status_code, pin, json=None):
        self.status_code = status_code
        self.pin = pin
        self.json = json

    def __str__(self):
        return f"{self.pin} - {self.status_code} - {str(self.json)}"

class Pin:
    def __init__(self, pin, json):
        self.pin = pin
        self.json = json
        timestamp_s = json.get("startTime") / 1000 if json else None
        self.time = datetime.datetime.fromtimestamp(timestamp_s) if timestamp_s else None

    def get_str_time(self):
        if self.time:
            return self.time.strftime("%H:%M")
        else:
            return "N/A"
    
    def get_diff_time(self):
        if self.time:
            diff = datetime.datetime.now() - self.time
            minutes = int(diff.total_seconds() / 60)
            return minutes
        else:
            return None

    def __str__(self):
        return f"{self.pin} - {self.get_str_time()} - {str(self.json)}"

def handle_exception(e: Exception, var = None):
    console.log(f"[bold red]Error:[/bold red] {e}")
    console.print_exception(show_locals=True)
    console.print(str(var))
    if EXIT_ON_EXCEPTION:
        exit(1)

### MAIN FUNCTIONS ###
async def check_pin(pin, session):
    global checked_pins
    try:
        checked_pins += 1
        async with session.get(URL + str(pin)) as response:
            if response.status == 200:
                json = await response.json()
                responses.append(Response(response.status, pin, json))
            elif response.status == 429:
                await asyncio.sleep(5)
            elif not response.status == 404:
                console.log(f"[yellow] unexcepted status code {response.status} for pin {pin}[/yellow]")
    except Exception as e:
        handle_exception(e)

async def search_pin():
    try:
        async with aiohttp.ClientSession() as session:
            while True:
                pin = random.randint(100000, 999999)
                await check_pin(pin, session)

                await asyncio.sleep(0.1)
    except Exception as e:
        handle_exception(e)

async def filter_responses():
    while True:
        for response in responses:
            try:
                responses.remove(response)
                if response.status_code == 200 and response.json:
                    pin = Pin(response.pin, response.json)
                    if pin.get_diff_time() is not None and pin.get_diff_time() <= MINUTES_TO_EXPIRED:
                        valid_pins.append(pin)
                await asyncio.sleep(0.1)
            except Exception as e:
                handle_exception(e, response)
        await asyncio.sleep(1)

            

async def render():
    with console.status("", spinner="aesthetic") as status:
            while True:
                pins = valid_pins
                pins = sorted(pins, key=lambda pin: pin.get_diff_time() or float('inf'))[:10]

                stats_panel = Panel(f"Checked Pins: {checked_pins}\nValid Pins: {len(valid_pins)}", title="Stats", style="bold cyan")
                pin_panel = Panel("\n".join([f"{pin.pin} - ({pin.get_diff_time()}m)" for pin in pins]), title="Valid Pins", style="bold green")
                status.update(Columns([stats_panel, pin_panel]))
                await asyncio.sleep(1)


### MAIN LOOP ###
async def main():
    asyncio.create_task(filter_responses())
    asyncio.create_task(render())
    for _ in range(NUM_THREADS):
        asyncio.create_task(search_pin())

    while True:
        await asyncio.sleep(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[bold red]Exiting...[/bold red]")