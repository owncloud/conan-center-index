from conan import ConanFile
from conan.tools.apple import is_apple_os
from conan.tools.build import check_min_cppstd
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.files import copy, get, replace_in_file, rmdir
from conan.tools.gnu import PkgConfigDeps
import os


required_conan_version = ">=2.0.9"
class LibCrashReporterQtConan(ConanFile):
    name = "libcrashreporter-qt"
    description = "Qt crash handler and crash reporter dialog built on Google Breakpad."
    topics = ("qt", "crash-reporter", "breakpad")
    license = "LGPL-2.1-only"
    homepage = "https://github.com/owncloud/libcrashreporter-qt"
    url = "https://github.com/conan-io/conan-center-index"

    # Upstream builds its libraries STATIC, whatever BUILD_SHARED_LIBS says.
    package_type = "static-library"
    settings = "os", "arch", "compiler", "build_type"
    options = {
        "fPIC": [True, False],
    }
    default_options = {
        "fPIC": True,
    }

    implements = ["auto_shared_fpic"]

    def layout(self):
        cmake_layout(self, src_folder="src")

    def validate(self):
        # Qt 6 needs C++17; upstream's CMAKE_CXX_STANDARD 14 is removed in source().
        check_min_cppstd(self, 17)

    def requirements(self):
        self.requires("qt/[>=6.7 <7]", transitive_headers=True, transitive_libs=True)
        # find_package(ECM NO_MODULE): KDEInstallDirs and KDECompilerSettings, for the build only;
        # not visible, so that consumers' CMakeDeps configs do not look for it.
        self.requires("extra-cmake-modules/[>=5.50 <7]", visible=False)
        if self.settings.os == "Linux":
            # pkg_check_modules(... breakpad breakpad-client); macOS and Windows build the bundled
            # breakpad sources instead.
            self.requires("breakpad/cci.20210521")

    def build_requirements(self):
        self.tool_requires("cmake/[>=3.21 <4]")
        if self.settings.os == "Linux" and not self.conf.get("tools.gnu:pkg_config", check_type=str):
            self.tool_requires("pkgconf/[>=2.2 <3]")

    def source(self):
        get(self, **self.conan_data["sources"][self.version]["libcrashreporter-qt"], strip_root=True)
        get(self, **self.conan_data["sources"][self.version]["breakpad"], strip_root=True,
            destination=os.path.join(self.source_folder, "3rdparty", "breakpad", "google-breakpad"))
        replace_in_file(self, os.path.join(self.source_folder, "CMakeLists.txt"), "set(CMAKE_CXX_STANDARD 14)", "")

    def generate(self):
        tc = CMakeToolchain(self)
        # dr.konqi integration: GPL, and Linux only.
        tc.cache_variables["ENABLE_GPL_CODE"] = False
        tc.cache_variables["ENABLE_CRASH_REPORTER"] = True
        # KDEInstallDirs picks lib64 on some Linux distributions; package_info() expects lib.
        tc.cache_variables["KDE_INSTALL_LIBDIR"] = "lib"
        tc.generate()

        CMakeDeps(self).generate()
        if self.settings.os == "Linux":
            # breakpad.pc and breakpad-client.pc from the breakpad package's components.
            PkgConfigDeps(self).generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def package(self):
        copy(self, "LICENSE.LGPL2.1", self.source_folder, os.path.join(self.package_folder, "licenses"))
        copy(self, "LICENSE", os.path.join(self.source_folder, "3rdparty", "breakpad", "google-breakpad"),
             os.path.join(self.package_folder, "licenses", "breakpad"))
        cmake = CMake(self)
        cmake.install()
        rmdir(self, os.path.join(self.package_folder, "lib", "cmake"))

    def package_info(self):
        self.cpp_info.set_property("cmake_file_name", "CrashReporterQt")

        if self.settings.os == "Linux":
            breakpad = ["breakpad::client"]
        else:
            breakpad = ["crashreporter-breakpad"]
            bundled = self.cpp_info.components["crashreporter-breakpad"]
            bundled.libs = ["crashreporter-breakpad"]
            bundled.includedirs = []
            if is_apple_os(self):
                bundled.system_libs = ["pthread"]
                # MachIPC.mm and the mach-o readers.
                bundled.frameworks = ["Foundation"]

        handler = self.cpp_info.components["handler"]
        handler.set_property("cmake_target_name", "CrashReporterQt::Handler")
        handler.libs = ["crashreporter-handler"]
        handler.includedirs = [os.path.join("include", "CrashReporterQt")]
        handler.requires = ["qt::qtCore"] + breakpad

        gui = self.cpp_info.components["gui"]
        gui.set_property("cmake_target_name", "CrashReporterQt::Gui")
        gui.libs = ["crashreporter-gui"]
        gui.includedirs = [os.path.join("include", "CrashReporterQt")]
        gui.requires = ["qt::qtCore", "qt::qtWidgets", "qt::qtNetwork"] + breakpad
