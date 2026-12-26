from os.path import join

import sh

from pythonforandroid.recipes.sdl2 import LibSDL2Recipe as Theirs
from pythonforandroid.toolchain import current_directory, shprint


class LibSDL2Recipe(Theirs):
    """python-for-android's own, but always compiled for speed.

    A test APK counts as a debug build, and then SDL is compiled without any
    optimization: the game ran at 2 to 4 fps."""

    def build_arch(self, arch):
        with current_directory(self.get_jni_dir()):
            shprint(sh.Command(join(self.ctx.ndk_dir, "ndk-build")), "V=1", "NDK_DEBUG=0", "APP_OPTIM=release",
                    _env=self.get_recipe_env(arch))


recipe = LibSDL2Recipe()
