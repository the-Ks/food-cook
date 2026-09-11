package com.foodcook.app;

import android.content.ContentValues;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.Iterator;

/** Durable domain documents. SQL schema versions are independent of document versions. */
@CapacitorPlugin(name = "LocalStore")
public class LocalStorePlugin extends Plugin {
    private SQLiteOpenHelper helper;

    @Override public void load() {
        helper = new SQLiteOpenHelper(getContext(), "food-cook.sqlite3", null, 1) {
            @Override public void onCreate(SQLiteDatabase db) {
                db.execSQL("CREATE TABLE documents (key TEXT PRIMARY KEY, value TEXT, revision INTEGER NOT NULL)");
                db.execSQL("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)");
            }
            @Override public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
                throw new IllegalStateException("Unsupported database migration");
            }
        };
    }

    private boolean allowed(String key) {
        return key != null && (key.equals("food-cook:recipe-drafts")
            || key.equals("food-cook:recipe-discovery-history")
            || key.equals("food-cook:personal-records")
            || key.equals("food-cook:voice-preference")
            || key.startsWith("food-cook:p03:draft:"));
    }

    private void put(SQLiteDatabase db, String key, String value, long revision) throws Exception {
        if (!allowed(key) || revision < 0) throw new IllegalArgumentException("Invalid document key or revision");
        try (Cursor cursor = db.rawQuery("SELECT revision FROM documents WHERE key=?", new String[]{key})) {
            if (cursor.moveToFirst() && cursor.getLong(0) >= revision) return;
        }
        ContentValues row = new ContentValues();
        row.put("key", key);
        if (value == null) row.putNull("value"); else row.put("value", value);
        row.put("revision", revision);
        db.insertWithOnConflict("documents", null, row, SQLiteDatabase.CONFLICT_REPLACE);
    }

    @PluginMethod public void initialize(PluginCall call) {
        try {
            SQLiteDatabase db = helper.getWritableDatabase();
            db.beginTransaction();
            try {
                boolean migrated;
                try (Cursor c = db.rawQuery("SELECT value FROM metadata WHERE key='legacy-v1'", null)) {
                    migrated = c.moveToFirst();
                }
                if (!migrated) {
                    JSObject entries = call.getObject("legacy", new JSObject());
                    Iterator<String> keys = entries.keys();
                    while (keys.hasNext()) {
                        String key = keys.next();
                        put(db, key, entries.getString(key), 0);
                    }
                    db.execSQL("INSERT INTO metadata(key,value) VALUES('legacy-v1','complete')");
                }
                db.setTransactionSuccessful();
            } finally { db.endTransaction(); }
            JSObject values = new JSObject();
            long revision = 0;
            try (Cursor c = db.rawQuery("SELECT key,value,revision FROM documents", null)) {
                while (c.moveToNext()) {
                    revision = Math.max(revision, c.getLong(2));
                    if (!c.isNull(1)) values.put(c.getString(0), c.getString(1));
                }
            }
            JSObject result = new JSObject();
            result.put("values", values);
            result.put("revision", revision);
            result.put("schemaVersion", db.getVersion());
            call.resolve(result);
        } catch (Exception error) { call.reject("Local database could not be opened", "STORE_INIT_FAILED"); }
    }

    @PluginMethod public void commit(PluginCall call) {
        try {
            JSONArray operations = call.getArray("operations");
            if (operations == null) throw new IllegalArgumentException("Missing operations");
            SQLiteDatabase db = helper.getWritableDatabase();
            db.beginTransaction();
            try {
                for (int i = 0; i < operations.length(); i++) {
                    JSONObject op = operations.getJSONObject(i);
                    put(db, op.getString("key"), op.isNull("value") ? null : op.getString("value"), op.getLong("revision"));
                }
                db.setTransactionSuccessful();
            } finally { db.endTransaction(); }
            call.resolve();
        } catch (Exception error) { call.reject("Local database write failed; pending changes retained", "STORE_WRITE_FAILED"); }
    }

    @Override protected void handleOnDestroy() {
        if (helper != null) helper.close();
    }
}
