[app]

# (str) Title of your application
title = KoinMint

# (str) Package name
package.name = koinmint

# (str) Package domain (needed for android/ios packaging)
package.domain = org.agungwin22

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,kv,atlas,json

# (list) List of inclusions using pattern matching
source.include_patterns = assets/*

# (list) Source files to exclude (let empty to not exclude anything)
source.exclude_exts = spec,pyc,pyo

# (list) List of directory to exclude (let empty to not exclude anything)
source.exclude_dirs = tests,bin,.buildozer,__pycache__

# (str) Application versioning (method 1)
version = 0.7.0

# (str) Application meta-data (method 2)
# version.regex = __version__ = ['"](.*)['"]
# version.filename = %(source.dir)s/main.py

# (list) Application requirements
# comma separated e.g. requirements = sqlite3,kivy
requirements = python3,kivy

# (str) Presplash of the application
# presplash.filename = %(source.dir)s/assets/koinmint.png

# (str) Icon of the application
icon.filename = %(source.dir)s/assets/koinmint.png

# (list) Supported orientations (landscape, sensorLandscape, portrait or all)
orientation = portrait

# (list) List of service to declare
#services = NAME:ENTRYPOINT_TO_PY

#
# OSX Specific
#

#
# Android specific
#

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (list) Permissions
# (prepend permission="android.permission.CAMERA" if you need camera)
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

# (int) Target Android API, should be as high as possible.
# android.api = 33

# (int) Minimum API your Android VIN supports.
# android.minapi = 21

# (int) Android SDK version to use
# android.sdk = 33

# (str) Android NDK version to use
# android.ndk = 25b

# (bool) Use --private data storage (True) or --dir public storage (False)
# android.private_storage = True

# (str) Android logcat filters to use
# android.logcat_filters = *:S python:D

# (bool) Copy library instead of making a libpymodules.so
# android.copy_libs = 1

# (list) The Android archs to build for, choices: armeabi-v7a, arm64-v8a, x86, x86_64
# In default mood, arm64-v8a is built.
android.archs = arm64-v8a

# (bool) enables Android auto backup feature (Android API >=23)
android.allow_backup = True

# (str) XML file for custom manifest
# android.manifest.xml =

# (str) Python for android branch to use, defaults to master
# p4a.branch = master

# (str) The directory in which python-for-android should look for your own build recipes (if any)
# p4a.recipe_dir =

# (str) Filename to capitalize for launcher icon
# android.entrypoint = org.kivy.android.PythonActivity

# (list) Java classes to add to the android manifest file
# android.add_jars =

# (list) add any extras to android manifest application tag
# android.add_aars =

# (list) Gradle dependencies to add (e.g. 'com.android.support:appcompat-v7:19.0.1')
# android.gradle_dependencies =

# (list) Java code to add to the android manifest tag
# android.add_src =

# (list) Android application meta-data to set (key=value format)
# android.meta_data =

# (list) Android library project to add (will be added as a
# project reference to the buildozer.spec)
# android.library_references =

# (str) OUIT/Keystore path for release signing
# android.keystore =

# (str) Keystore alias name
# android.keystore_alias =

# (bool) If True, then skip trying to update the Android SDK
# no-sdk-update = False


[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (int) Display warning if buildozer is run as root (0 = no, 1 = yes)
warn_on_root = 1

# (str) Path to build artifact storage, relative to buildozer.spec
# build_dir = ./.buildozer

# (str) Path to build output (i.e. .apk, .aab) storage
# bin_dir = ./bin