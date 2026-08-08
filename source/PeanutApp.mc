import Toybox.Application;
import Toybox.Lang;
import Toybox.WatchUi;

class PeanutApp extends Application.AppBase {

    function initialize() {
        AppBase.initialize();
    }

    // onStart() is called on application start up
    function onStart(state as Dictionary?) as Void {
    }

    // onStop() is called when your application is exiting
    function onStop(state as Dictionary?) as Void {
    }

    // Return the initial view of your application here
    function getInitialView() as [Views] or [Views, InputDelegates] {
        var view = new PeanutView();
        var delegate = new PeanutDelegate(view);
        var uploader = new WorkoutUploader(view);

        uploader.uploadLastActivity();

        return [ view, delegate ];
    }

}

function getApp() as PeanutApp {
    return Application.getApp() as PeanutApp;
}