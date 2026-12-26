import os
from pythonforandroid.recipe import BootstrapNDKRecipe


class LibSDL2Image(BootstrapNDKRecipe):
    """PNG and JPG only (built in), so none of the outside libraries."""
    version = '2.8.2'
    url = 'https://github.com/libsdl-org/SDL_image/releases/download/release-{version}/SDL2_image-{version}.tar.gz'
    dir_name = 'SDL2_image'

    def get_include_dirs(self, arch):
        return [os.path.join(self.ctx.bootstrap.build_dir, "jni", "SDL2_image", "include")]


recipe = LibSDL2Image()
