// Places / updates the BG3D and FG3D layers of the open project (one undo step, project is NOT saved).
// -> work/ae_apply_log.txt and three proof frames per shot in work/ae_check
$.evalFile(new File(new File($.fileName).parent.fsName + "/ae_core.jsxinc"));
bg3d(true);
