import Toybox.Activity;
import Toybox.Application;
import Toybox.Application.Storage;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.UserProfile;
import Toybox.WatchUi;

class WorkoutUploader {

    var view;

    function initialize(peanutView as PeanutView) {
        view = peanutView;
    }

    function uploadLastActivity() as Void {
        var apiUrl = Application.getApp().getProperty("apiUrl");
        if (apiUrl == null || apiUrl.equals("")) {
            view.setStatus("Set API URL");
            WatchUi.requestUpdate();
            return;
        }

        var iterator = UserProfile.getUserActivityHistory();
        if (iterator == null) {
            view.setStatus("No history");
            WatchUi.requestUpdate();
            return;
        }

        var activity = iterator.next();
        if (activity == null) {
            view.setStatus("No activity");
            WatchUi.requestUpdate();
            return;
        }

        var payload = buildPayload(activity);
        var startTime = payload.get("startTime");
        if (startTime != null && wasRecentlyUploaded(startTime)) {
            view.setStatus("Already sent");
            WatchUi.requestUpdate();
            return;
        }

        var apiKey = Application.getApp().getProperty("apiKey");
        var headers = {} as Dictionary;
        if (apiKey != null && !apiKey.equals("")) {
            headers.put("Authorization", "Bearer " + apiKey);
        }

        var options = {
            :method => Communications.HTTP_REQUEST_METHOD_POST,
            :headers => headers,
            :responseType => Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON,
            :context => startTime
        };

        view.setStatus("Uploading...");
        WatchUi.requestUpdate();

        Communications.makeWebRequest(apiUrl, payload, options, method(:onWebResponse));
    }

    function buildPayload(activity as UserProfile.UserActivity) as Dictionary {
        var payload = {
            "source" => "peanut"
        } as Dictionary;

        if (activity.distance != null) {
            payload.put("distanceMeters", activity.distance);
        }

        if (activity.duration != null) {
            payload.put("durationSeconds", activity.duration.value() / 1000);
        }

        if (activity.startTime != null) {
            payload.put("startTime", activity.startTime.value());
        }

        if (activity.type != null) {
            payload.put("sport", sportToString(activity.type));
        }

        return payload;
    }

    function sportToString(sport as Activity.Sport) as String {
        if (sport == Activity.SPORT_RUNNING) {
            return "running";
        }
        if (sport == Activity.SPORT_CYCLING) {
            return "cycling";
        }
        if (sport == Activity.SPORT_SWIMMING) {
            return "swimming";
        }

        return "other";
    }

    function wasRecentlyUploaded(startTime as Lang.Object) as Boolean {
        var lastUploaded = Storage.getValue("lastUploadedStartTime");
        return lastUploaded != null && lastUploaded.equals(startTime);
    }

    function onWebResponse(responseCode as Number, data as Dictionary or String or Null, context as Lang.Object or Null) as Void {
        if (responseCode == 200 || responseCode == 201) {
            if (context != null) {
                Storage.setValue("lastUploadedStartTime", context);
            }

            view.setStatus("Uploaded!");
        } else if (responseCode == Communications.BLE_CONNECTION_UNAVAILABLE) {
            view.setStatus("No phone link");
        } else if (responseCode == Communications.NETWORK_REQUEST_TIMED_OUT) {
            view.setStatus("Timed out");
        } else {
            view.setStatus("Failed: " + responseCode);
        }

        WatchUi.requestUpdate();
    }
}
