from setuptools import setup
from setuptools.command.install import install


class ReminderInstall(install):
    def run(self):
        install.run(self)


setup(name="reset-reminder", version="1.0.0", cmdclass={"install": ReminderInstall})
