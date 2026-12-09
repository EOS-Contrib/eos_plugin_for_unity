# Migrating a project to 7.0.0+

In 7.0.0 the plugin's package, assembly and namespace names changed from `com.playeveryware.eos` / `PlayEveryWare.*`
to `com.epicgames.eos.unityplugin` / `Epic.OnlineServices.UnityPlugin.*`. Follow these steps to update a project
that uses an earlier version of the plugin.

The rename is find-and-replace; renaming files is optional.

**Before you start:** back up the project or commit it to source control.

## Step 1: Replace the package (required)

Because the package name changed, the Package Manager can't update the old package to 7.0.0: it treats
the new one as a different package. Replace it instead.

1. Open **Window > Package Manager**, select the old package (**Epic Online Services Plugin for Unity**)
   and select **Remove**. The Unity console now shows compile errors, and they stay after you add the
   7.0.0 package. That's expected: Step 2 fixes them.
2. Add the 7.0.0 package the same way you installed the old one:
   - Tarball: **+ > Add package from tarball…** and select `com.epicgames.eos.unityplugin-7.0.0.tgz`.
   - Git URL: **+ > Add package from git URL…** with the 7.0.0 tag, for example
     `https://github.com/EOS-Contrib/eos_plugin_for_unity_upm.git#v7.0.0`.
   - From disk: **+ > Add package from disk…** and select the 7.0.0 package's `package.json`.
3. Close Unity before Step 2.

> [!NOTE]
> Removing the old package before you add the new one is important. While both are installed, Unity shows errors
> about duplicate GUIDs. For a package added from disk, Unity also changes the `.meta` files in the 7.0.0
> package folder, which breaks references. If that happened, close Unity, delete the folder's contents
> and extract the 7.0.0 package into it again.

> [!IMPORTANT]
> If you added the 7.0.0 package from a tarball or from disk and its path contains `com.playeveryware.eos`,
> Step 2 also changes that path in `Packages/manifest.json`. Either rename the folder to match the new path,
> or change the path in the manifest back.
>
> If you added the package from disk and its folder is inside your project, we recommend excluding that
> folder from the Step 2 search, so the files of the 7.0.0 package itself stay unchanged.

> [!NOTE]
> If you installed the plugin from a scoped registry, remember to remove the old `com.playeveryware.eos`
> scope. Otherwise Step 2 renames it, and the new scope is listed twice.

## Step 2: Replace these strings (required)

Search all text files under `Assets/`, `Packages/` and `ProjectSettings/` (`.cs`, `.asmdef`,
`.asmref`, `.unity`, `.prefab`, `.asset`, `.xml`, `.json`, `.java`, and your own build scripts)
with any tool that can search and replace across files, such as VS Code. The search must be **case-sensitive**.

| # | Replace | With | What it fixes |
|---|---|---|---|
| 1 | `com.playeveryware.eos` | `com.epicgames.eos.unityplugin` | Package and assembly names, such as `com.playeveryware.eos.core` in `.asmdef` and `.asmref` references, scenes, prefabs and `link.xml` |
| 2 | `PlayEveryWare.EpicOnlineServices` | `Epic.OnlineServices.UnityPlugin` | Namespaces, `using` lines, fully qualified type names, including UnityEvent targets in scenes and prefabs |
| 3 | `PlayEveryWare.Common` | `Epic.OnlineServices.UnityPlugin.Common` | Same as #2, for the `Common` namespace |

### If you imported the samples

If you haven't modified the samples, remove them and import them again from 7.0.0. Otherwise, also replace
these:

| # | Replace | With | What it fixes |
|---|---|---|---|
| 1 | `com.playeveryware.googlelogin` | `com.epicgames.eos.unityplugin.googlelogin` | Google sign-in sample: `package` line in `login.java` and the `AndroidJavaClass` name |
| 2 | `using EpicOnlineServices` | `using Epic.OnlineServices.UnityPlugin` | Short `using` forms in the samples, such as `using EpicOnlineServices;` |

> [!NOTE]
> If your own code also uses other short forms, such as `EpicOnlineServices.Config`, the compiler
> reports them in Step 3. Change them to the full name, for example `Epic.OnlineServices.UnityPlugin.Config`.

> [!TIP]
> Instead of doing all of Step 2 by hand (including the samples), you can run the
> [migration script](https://github.com/EOS-Contrib/eos_plugin_for_unity/blob/release-7.0.0/tools/scripts/migrate_project_to_new_package_name.py)
> (Python 3.8 or later) after Step 1, with Unity closed:
>
> ```
> python migrate_project_to_new_package_name.py --project-path <your project>
> ```
>
> Add `--dry-run` to only preview the changes. Without it, the script shows the changes, asks you to confirm,
> and backs up every file before changing it. Then continue with Step 3.

## Step 3: Open Unity and check

1. Open the project and let Unity resolve the packages.
2. Check that:
   - the Unity console shows no compile errors
   - a case-insensitive search for `playeveryware` only finds cosmetic leftovers, such as sample readme titles
     and asmdef file names (see Optional below), and the files of a package folder you excluded from the Step 2 search (see Step 1)
   - `Packages/manifest.json` lists `com.epicgames.eos.unityplugin` and not `com.playeveryware.eos`
3. Test your application to confirm it works as expected.

## Optional (no functional impact)

If you ran the migration script, it has already done this.

| What | Old | New |
|---|---|---|
| Asmdef file names | `com.playeveryware.eos.samples*.asmdef` | `com.epicgames.eos.unityplugin.samples*.asmdef` (keep the `.meta`) |
