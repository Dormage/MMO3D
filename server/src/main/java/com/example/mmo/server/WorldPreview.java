package com.example.mmo.server;

import com.google.gson.*;
import java.nio.file.*;
import java.util.*;
import java.io.IOException;

/** One offline renderer per local dashboard. No game-loop or persistence access. */
final class WorldPreview implements AutoCloseable {
    private Process child;
    private Path dir;
    private String session, map;
    private int revision;
    private record Point(double x,double height,double z) {
        boolean valid(){return Math.abs(x)<10000 && Math.abs(z)<10000 && Math.abs(height)<10000;}
    }
    private record Site(String layer,String key,Point point,double yaw,int index){}
    private record Draft(Point focus,double angle,double distance,double pitch,List<Site> sites){}
    private static final Gson JSON=new Gson();

    synchronized Object request(String region,JsonObject body) throws IOException {
        String action=body.has("action")?body.get("action").getAsString():"";
        boolean start=action.equals("start");
        if(!start && (child==null || !region.equals(map) || !body.has("session") ||
                !session.equals(body.get("session").getAsString())))
            throw new IllegalArgumentException("Preview session ended.");
        if(action.equals("close")){close();return Map.of();}
        if(start || action.equals("update")){
            Draft draft;
            try { draft=JSON.fromJson(body.get("draft"),Draft.class); }
            catch(RuntimeException e){throw new IllegalArgumentException("Invalid preview data.");}
            if(draft==null || draft.focus==null || !draft.focus.valid() || !(draft.distance>=3 && draft.distance<=90)
                    || !(draft.pitch>=10 && draft.pitch<=89) || !Double.isFinite(draft.angle)
                    || draft.sites==null || draft.sites.size()>2208)
                throw new IllegalArgumentException("Invalid preview camera or layout.");
            for(var p:draft.sites)
                if(p==null || p.key==null || !p.key.matches("[a-zA-Z0-9_-]{1,80}") ||
                    p.layer==null || !Set.of("layout","resources","npcs").contains(p.layer)
                    || p.point==null || !p.point.valid() || !Double.isFinite(p.yaw))
                    throw new IllegalArgumentException("Invalid preview placement.");
            if(start){
                close();
                dir=Files.createTempDirectory("mmo-preview-");
                session=UUID.randomUUID().toString();
                map=region;
                revision=0;
            }
            var data=JSON.toJsonTree(draft).getAsJsonObject();
            data.addProperty("revision",++revision);
            Files.writeString(dir.resolve("next"),data.toString());
            Files.move(dir.resolve("next"),dir.resolve("draft.json"),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
            if(start) launch();
            Files.deleteIfExists(dir.resolve("frame"+(revision-1)+".jpg"));
        }
        if(!child.isAlive()){
            close();
            throw new IllegalArgumentException("Godot preview closed. Check server/build/world-preview.log and the display.");
        }
        var result=new HashMap<String,Object>();
        result.put("session",session);
        result.put("revision",revision);
        Path frame=dir.resolve("frame"+revision+".jpg");
        if(Files.exists(frame)){
            long stamp=Files.getLastModifiedTime(frame).toMillis();
            if(!body.has("stamp") || body.get("stamp").getAsLong()!=stamp){
                result.put("stamp",stamp);
                result.put("image",Base64.getEncoder().encodeToString(Files.readAllBytes(frame)));
            }
        }
        return result;
    }

    private void launch() {
        var local=Path.of(System.getProperty("user.home"),"Downloads","Godot_v4.7.2-stable_linux.x86_64");
        var godot=System.getenv().getOrDefault("GODOT",Files.isExecutable(local)?local.toString():"godot");
        var builder=new ProcessBuilder(godot,"--path","..","--windowed","--resolution","960x540","--audio-driver","Dummy",
                "--rendering-method","gl_compatibility","--script","res://tools/world_preview.gd","--",
                "--region="+map,"--nopop","--temporary-bag","--performance-3d");
        builder.environment().put("MMO_PREVIEW_DIR",dir.toString());
        builder.redirectErrorStream(true).redirectOutput(Path.of("build/world-preview.log").toFile());
        try {child=builder.start();}
        catch(IOException e){close();throw new IllegalArgumentException("Could not launch Godot. Set GODOT to the executable path.");}
    }

    public synchronized void close(){
        if(child!=null && child.isAlive()) child.destroy();
        child=null;
        if(dir==null)return;
        try(var files=Files.list(dir)){
            for(var f:files.toList()) Files.deleteIfExists(f);
            Files.deleteIfExists(dir);
        }catch(IOException ignored){}
        dir=null;
    }
}
