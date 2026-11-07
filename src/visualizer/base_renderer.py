from abc import ABC, abstractmethod


class BaseRenderer(ABC):
    @abstractmethod
    def display(self, output: list[str]) -> None:
        pass
