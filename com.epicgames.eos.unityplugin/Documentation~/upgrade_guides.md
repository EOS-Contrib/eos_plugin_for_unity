# Migrating a project to 7.0.0

In 7.0.0 the plugin's package, assembly and namespace names changed from `com.playeveryware.eos` / `PlayEveryWare.*`
to `com.epicgames.eos.unityplugin` / `Epic.OnlineServices.UnityPlugin.*`. Follow these steps to update a project
that uses an earlier version of the plugin.

The rename is find-and-replace only. You don't need to rename any files.

**Before you start:** back up the project or commit it to source control.

## Step 1: Replace the package in the Package Manager (required)

Because the package name changed, the Package Manager can't update the old package to 7.0.0: it treats
the new one as a different package. Replace it instead:

1. Open **Window > Package Manager**, select the old package (**Epic Online Services Plugin for Unity**,
   6.x) and select **Remove**. Until the new package is installed, the Unity console shows compile errors.
   That's expected.
2. Add the 7.0.0 package the same way you installed the old one:
   - Tarball: **+ > Add package from tarball…** and select `com.epicgames.eos.unityplugin-7.0.0.tgz`.
   - Git URL: **+ > Add package from git URL…** with the 7.0.0 tag, for example
     `https://github.com/EOS-Contrib/eos_plugin_for_unity_upm.git#v7.0.0`.
   - From disk: **+ > Add package from disk…** and select the 7.0.0 package's `package.json`.
3. Close Unity before Step 2.

> [!NOTE]
> Remove the old package before you add the new one. While both are installed, Unity shows errors about
> duplicate GUIDs or plugins.
>
> If you install from disk and added the 7.0.0 package while the old one was still installed, Unity may
> have changed files in the 7.0.0 package folder. After you remove the old package, extract the 7.0.0
> package into that folder again before you next open the project.

### Installed from disk: the simplest way

Instead of the steps above, you can reuse the old package folder:

1. Close Unity.
2. Delete the contents of the old package folder (the folder that contains its `package.json`).
3. Extract the 7.0.0 package into that same folder.
4. Do Step 2. It also renames the package key in `Packages/manifest.json`, so the manifest keeps
   pointing to the same folder under the new package name.

> [!IMPORTANT]
> If the folder's path contains `com.playeveryware.eos` (for example `…/com.playeveryware.eos/`), Step 2
> also changes that path in `Packages/manifest.json`. Rename the folder to match, or change the path
> back after Step 2.

## Step 2: Replace these strings, in this order (required)

Search **all text files** under `Assets/`, `Packages/` and `ProjectSettings/` (`.cs`, `.asmdef`,
`.asmref`, `.unity`, `.prefab`, `.asset`, `.xml`, `.json`, `.java`, and your own build scripts).
Use **case-sensitive** search and do the rows **in order**: earlier rows contain the text of later rows.

| # | Replace | With | What it fixes |
|---|---|---|---|
| 1 | `com.playeveryware.eos` | `com.epicgames.eos.unityplugin` | asmdef/asmref references by name (`.core`, `-Editor`, `.samples*`, `.tests*`); `InternalsVisibleTo`; UnityEvent assembly names in scenes and prefabs; `link.xml` assemblies; package names in your own scripts |
| 2 | `PlayEveryWare.EpicOnlineServices` | `Epic.OnlineServices.UnityPlugin` | `namespace` / `using` / fully qualified names; UnityEvent targets; `link.xml` types; type names in strings |
| 3 | `PlayEveryWare.Common` | `Epic.OnlineServices.UnityPlugin.Common` | Same as #2, for the `Common` namespace |

### If you imported the samples

Also replace these, after the rows above:

| # | Replace | With | What it fixes |
|---|---|---|---|
| 4 | `com.playeveryware.googlelogin` | `com.epicgames.eos.unityplugin.googlelogin` | Google sign-in sample: `package` line in `login.java` and the `AndroidJavaClass` name |
| 5 | `using EpicOnlineServices` | `using Epic.OnlineServices.UnityPlugin` | Short `using` forms in the samples, such as `using EpicOnlineServices;` |

> [!NOTE]
> If your own code also uses other short forms, such as `EpicOnlineServices.Config`, the compiler
> reports them in Step 3. Change them to the full name, for example `Epic.OnlineServices.UnityPlugin.Config`.

## Step 3: Open Unity and check

1. Open the project and let Unity resolve the packages.
2. Check that:
   - the Unity console shows no compile errors
   - a search for `playeveryware` (case-insensitive, including `.unity`, `.prefab` and `.asset` files)
     only finds cosmetic leftovers, such as sample readme titles and asmdef file names
   - `Packages/manifest.json` lists `com.epicgames.eos.unityplugin` and no `com.playeveryware.eos`
3. Test your application.

## Optional (no functional impact)

| What | Old | New |
|---|---|---|
| Asmdef file names | `com.playeveryware.eos.samples*.asmdef` | `com.epicgames.eos.unityplugin.samples*.asmdef` (keep the `.meta`) |
