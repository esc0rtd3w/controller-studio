"""SDL gamepad mappings with generic joystick fallback."""
import os
from ..catalog import DATA, guid_identity
from ..models import Snapshot, BUTTONS
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
os.environ.setdefault('SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', '1')
os.environ.setdefault('SDL_GAMECONTROLLERCONFIG_FILE', str(DATA / 'gamecontrollerdb.txt'))
import pygame
from pygame._sdl2 import controller

class Device:
    def __init__(self, index):
        self.joystick = pygame.joystick.Joystick(index)
        self.instance = self.joystick.get_instance_id()
        self.name = self.joystick.get_name()
        self.guid = self.joystick.get_guid()
        self.vendor, self.product, self.bus = guid_identity(self.guid)
        self.pad = None
        self.mapping_error = ''
        if controller.is_controller(index):
            try:
                self.pad = controller.Controller(index)
            except pygame.error as error:
                self.mapping_error = str(error)

    def info(self):
        return {'name': self.name, 'instance_id': self.instance, 'guid': self.guid,
                'vendor_id': self.vendor, 'product_id': self.product, 'connection': self.bus or 'Not reported',
                'mapped': self.pad is not None, 'axes': self.joystick.get_numaxes(),
                'buttons': self.joystick.get_numbuttons(), 'hats': self.joystick.get_numhats(),
                'mapping': self.pad.get_mapping() if self.pad else None,
                'mapping_error': self.mapping_error}

    def sample(self):
        j = self.joystick
        state = Snapshot(axes=[j.get_axis(i) for i in range(j.get_numaxes())],
                         buttons=[bool(j.get_button(i)) for i in range(j.get_numbuttons())],
                         hats=[j.get_hat(i) for i in range(j.get_numhats())], power=j.get_power_level())
        if self.pad:
            for i in range(6):
                value = self.pad.get_axis(i)
                state.standard_axes.append(max(-1.0, min(1.0, value / (32768 if value < 0 else 32767))))
            state.standard_buttons = [bool(self.pad.get_button(i)) for i in range(len(BUTTONS))]
        return state

    def rumble(self, low, high, duration=700):
        return (self.pad or self.joystick).rumble(low, high, duration)

    def stop(self):
        try:
            (self.pad or self.joystick).stop_rumble()
        except pygame.error:
            pass

    def close(self):
        self.stop()
        if self.pad:
            self.pad.quit()
        self.joystick.quit()

class SDLBackend:
    def __init__(self):
        pygame.display.init()
        pygame.joystick.init()
        controller.init()
        self.devices = {}
        self.errors = []
        self.scan()

    def scan(self):
        seen = set()
        for index in range(pygame.joystick.get_count()):
            try:
                j = pygame.joystick.Joystick(index)
                instance = j.get_instance_id()
                seen.add(instance)
                if instance not in self.devices:
                    self.devices[instance] = Device(index)
            except pygame.error as error:
                self.errors.append(str(error))
        for instance in set(self.devices) - seen:
            self.devices.pop(instance).close()
        self.errors = self.errors[-10:]

    def pump(self):
        events = pygame.event.get()
        changed = any(e.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED,
                                  pygame.CONTROLLERDEVICEREMAPPED) for e in events)
        if changed:
            self.scan()
        return changed

    def close(self):
        for device in self.devices.values():
            device.close()
        self.devices.clear()
        controller.quit()
        pygame.joystick.quit()
        pygame.display.quit()
