import Toybox.Lang;
import Toybox.WatchUi;

class PeanutDelegate extends WatchUi.BehaviorDelegate {

    var view;
    var uploader;

    function initialize(peanutView as PeanutView) {
        BehaviorDelegate.initialize();
        view = peanutView;
        uploader = new WorkoutUploader(view);
    }

    function onSelect() as Boolean {
        uploader.uploadLastActivity();
        return true;
    }
}