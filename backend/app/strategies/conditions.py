from datetime import date
from operator import ge, le
from typing import Callable
from abc import ABC, abstractmethod


class Condition(ABC):
    OPERATORS: dict[str, Callable[[float, float], bool]] = {
        "below_or_equal": le,
        "above_or_equal": ge,
    }

    @abstractmethod
    def __init__(self, comparison: str) -> None:
        if comparison not in self.OPERATORS:
            supported = ", ".join(sorted(self.OPERATORS))
            raise ValueError(f"Unsupported price comparison '{comparison}'. Use one of: {supported}.")
        self.comparison = comparison

    @abstractmethod
    def is_met(self) -> None:
        raise NotImplementedError

    def record_trigger(self) -> None:
        return None
    
    
    def reset_state(self) -> None:
        return None
    
    @abstractmethod
    def describe(self) -> None:
        raise NotImplementedError 
    
    def refresh(self) -> None:  
        return None 


class DateGapCondition(Condition):
    def __init__(self, gap: int = 1, comparison: str = "below_or_equal") -> None:
        super().__init__(comparison)

        if not isinstance(gap, int) or gap <= 0:
            raise ValueError("'gap' must be a positive integer.")
        self.gap = gap
        self.last_triggered_date = None

    def is_met(self, current_date: date, price: float | None = None) -> bool:
        if self.last_triggered_date is None:
            return True

        return (current_date - self.last_triggered_date).days >= self.gap

    def record_trigger(self, current_date: date) -> None:
        self.last_triggered_date = current_date

    def reset_state(self) -> None:
        self.last_triggered_date = None

    def describe(self) -> str:
        return f"date gap is at least {self.gap} day(s)"


class PriceCondition(Condition):

    def __init__(self, trigger_price: float, comparison: str = "below_or_equal") -> None:
        super().__init__(comparison=comparison)
        if not isinstance(trigger_price, int | float) or trigger_price <= 0:
            raise ValueError("'trigger_price' must be a positive number.")

        self.trigger_price = trigger_price

    def is_met(self, current_date: date, price: float | None = None) -> bool:
        if price is None:
            return False

        compare = self.OPERATORS[self.comparison]
        return compare(price, self.trigger_price)

    def record_trigger(self, current_date: date) -> None:
        return

    def reset_state(self) -> None:
        return

    def describe(self) -> str:
        return f"close is {self.comparison} {self.trigger_price}"

class MovingAVGCondition(Condition):

    def __init__(self, window: int, comparison: str = "below_or_equal") -> None:
        super().__init__(comparison=comparison)

        if not isinstance(window, int) or window <= 0:
            raise ValueError("'window' must be a positive integer.")

        self.window = window
        self.moving_price = []
    
    
    def is_met(self, current_date: date | None = None, price: float | None = None) -> bool:
        if price is None:
            return False
        self.refresh(price)
        if len(self.moving_price) != self.window:
            return False
        
        compare = self.OPERATORS[self.comparison]
        return compare(price, sum(self.moving_price)/len(self.moving_price))

    def refresh(self, price) -> None:
        if len(self.moving_price) == self.window:
            self.moving_price.pop(0)
        self.moving_price.append(price)
        return

    def record_trigger(self, current_date: date) -> None:
        return

    def reset_state(self) -> None:
        self.moving_price = []
        return

    def describe(self) -> str:
        return f"close is {self.comparison} {self.window}-day moving average"

class DailyReturnCondition(Condition):
    def __init__(self, trigger_return: float, comparison: str = "below_or_equal") -> None:
        super().__init__(comparison=comparison)
        if not isinstance(trigger_return, int | float) or trigger_return <= -1:
            raise ValueError("'trigger_return' must be a number greater than -1.")
        self.trigger_return = trigger_return
        self.base_price = None

    def is_met(self, current_date: date | None = None, price: float | None = None) -> bool:
        if price is None:
            return False

        if self.base_price is None:
            self.refresh(price)
            return False
        
        compare = self.OPERATORS[self.comparison]
        daily_return = (price - self.base_price) / self.base_price
        trigger = compare(daily_return, self.trigger_return)
        self.refresh(price)
        return trigger

    def refresh(self, price) -> None:
        self.base_price = price
        return 

    def reset_state(self) -> None:
        self.base_price = None
        return

    def describe(self) -> str:
        return f"daily return is {self.comparison} {self.trigger_return:.2%}"
