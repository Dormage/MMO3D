import java.nio.file.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
class EyeFixture {
 public static void main(String[] args)throws Exception{
 var dir=Files.createTempDirectory(Path.of("build"),"eye-live-");
 var store=new PlayerStore(dir.resolve("mmo3d.sqlite"));
 var map=NavigationMap.load(Path.of("maps/wetlands.nav"));
 for(int i=0;i<2;i++){
 int id=store.list(store.authenticate("eye_player"+i,"arena_test",true)).getFirst().id();
 var p=new NavigationMap.Point(-78750,-7750,0);
 store.travel(id,"town","wetlands",map.point(map.uniqueSurface(p.horizontal())));
 }
 System.out.println(dir);
 }}
