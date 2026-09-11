package com.foodcook.app;

import android.os.Bundle;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    private boolean backDispatchInFlight = false;
    private OnBackPressedCallback backPressedCallback;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(LocalStorePlugin.class);
        super.onCreate(savedInstanceState);
        backPressedCallback = new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                dispatchBack();
            }
        };
        getOnBackPressedDispatcher().addCallback(this, backPressedCallback);
    }

    @Override
    public void onBackPressed() {
        dispatchBack();
    }

    private void dispatchBack() {
        final WebView webView = getBridge() == null ? null : getBridge().getWebView();
        if (webView == null || backDispatchInFlight) {
            if (webView == null) {
                finish();
            }
            return;
        }

        backDispatchInFlight = true;
        webView.evaluateJavascript(
            "(function(){try{return !!(window.FoodCookBackNavigation&&window.FoodCookBackNavigation.handle&&window.FoodCookBackNavigation.handle());}catch(e){return false;}})()",
            value -> runOnUiThread(() -> {
                backDispatchInFlight = false;
                if ("true".equals(value)) return;
                if (webView.canGoBack()) {
                    webView.goBack();
                    return;
                }
                // The AndroidX dispatcher is still active here; calling
                // super.onBackPressed() would dispatch this callback again.
                finish();
            })
        );
    }

    @Override
    public void onDestroy() {
        if (backPressedCallback != null) backPressedCallback.remove();
        backPressedCallback = null;
        super.onDestroy();
    }
}
