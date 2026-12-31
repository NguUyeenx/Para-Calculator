"""Monitor-local physical coordinates, shared by views and capture consumers."""
from dataclasses import dataclass


@dataclass(frozen=True)
class DisplayContext:
    identity: str
    native_name: str
    physical_size: tuple[int, int]
    scale: float

    @classmethod
    def from_screen(cls, screen, index=0):
        name = screen.name()
        rect, scale = screen.geometry(), screen.devicePixelRatio()
        return cls(name or f'screen-{index}', name,
                   (round(rect.width()*scale), round(rect.height()*scale)), float(scale))

    def to_logical(self, x, y):
        return x/self.scale, y/self.scale


def select_screen(requested, screens, primary):
    return next((screen for index, screen in enumerate(screens)
                 if DisplayContext.from_screen(screen, index).identity == requested), primary)
