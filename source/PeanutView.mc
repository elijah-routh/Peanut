import Toybox.Graphics;
import Toybox.WatchUi;

class PeanutView extends WatchUi.View {

    var status = "Ready";

    function initialize() {
        View.initialize();
    }

    function onLayout(dc as Dc) as Void {
    }

    function onShow() as Void {
    }

    function onUpdate(dc as Dc) as Void {
        dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_BLACK);
        dc.clear();

        dc.drawText(
            dc.getWidth() / 2,
            45,
            Graphics.FONT_MEDIUM,
            "Workout Publisher",
            Graphics.TEXT_JUSTIFY_CENTER
        );

        dc.drawText(
            dc.getWidth() / 2,
            100,
            Graphics.FONT_MEDIUM,
            status,
            Graphics.TEXT_JUSTIFY_CENTER
        );

        dc.drawText(
            dc.getWidth() / 2,
            150,
            Graphics.FONT_SMALL,
            "START to upload",
            Graphics.TEXT_JUSTIFY_CENTER
        );

        dc.drawText(
            dc.getWidth() / 2,
            dc.getHeight() - 30,
            Graphics.FONT_XTINY,
            "Set URL in Connect app",
            Graphics.TEXT_JUSTIFY_CENTER
        );
    }

    function setStatus(newStatus) {
        status = newStatus;
    }

    function onHide() as Void {
    }
}