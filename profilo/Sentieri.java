import com.onthegomap.planetiler.FeatureCollector;
import com.onthegomap.planetiler.FeatureMerge;
import com.onthegomap.planetiler.Planetiler;
import com.onthegomap.planetiler.Profile;
import com.onthegomap.planetiler.VectorTile;
import com.onthegomap.planetiler.config.Arguments;
import com.onthegomap.planetiler.reader.SourceFeature;
import com.onthegomap.planetiler.reader.osm.OsmElement;
import com.onthegomap.planetiler.reader.osm.OsmRelationInfo;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;

/**
 * Livello Sentieri di TacNav: sentieri (highway=path e via_ferrata) con la difficoltà, e tratti dei
 * percorsi escursionistici (relazioni route=hiking/foot) con rete, numero e nome, negli stessi campi
 * route_N_* di transportation_name di OpenMapTiles.
 */
public class Sentieri implements Profile {
  record Route(long id, String network, String ref, String name) implements OsmRelationInfo {}

  private static final List<String> NETWORKS = List.of("iwn", "nwn", "rwn", "lwn");

  private static int rank(Route r) {
    int i = NETWORKS.indexOf(r.network());
    return i < 0 ? NETWORKS.size() : i;
  }

  @Override
  public List<OsmRelationInfo> preprocessOsmRelation(OsmElement.Relation rel) {
    if (rel.hasTag("type", "route") && rel.hasTag("route", "hiking", "foot")
      && !rel.hasTag("state", "proposed", "abandoned") ) {
      // Senza rete: quasi sempre un sentiero locale.
      String net = rel.getString("network");
      return List.of(new Route(rel.id(), net == null ? "lwn" : net, rel.getString("ref"), rel.getString("name")));
    }
    return null;
  }

  @Override
  public void processFeature(SourceFeature sf, FeatureCollector out) {
    if (!sf.canBeLine() || !sf.hasTag("highway")) return;
    String hw = sf.getString("highway");
    if ("path".equals(hw) || "via_ferrata".equals(hw)) {
      var f = out.line("sentieri").setMinZoom(12).setMinPixelSize(0).setPixelTolerance(0.5)
        .setAttr("class", hw)
        .setAttr("sac_scale", sf.getString("sac_scale"))
        .setAttr("cai_scale", sf.getString("cai_scale"))
        .setAttr("bicycle", "designated".equals(sf.getString("bicycle")) ? "designated" : null);
      if (sf.hasTag("tunnel", "yes", "building_passage")) f.setAttr("brunnel", "tunnel");
      else if (sf.hasTag("bridge", "yes")) f.setAttr("brunnel", "bridge");
    }
    var members = sf.relationInfo(Route.class);
    if (members.isEmpty()) return;
    List<Route> routes = new ArrayList<>();
    for (var m : members) if (routes.stream().noneMatch(r -> r.id() == m.relation().id())) routes.add(m.relation());
    routes.sort(Comparator.comparingInt(Sentieri::rank)
      .thenComparing(r -> r.ref() == null ? "\uffff" : r.ref()).thenComparingLong(Route::id));
    var f = out.line("percorsi").setMinZoom(12).setMinPixelSize(0).setPixelTolerance(0.5);
    int n = 0;
    for (Route r : routes) {
      if (++n > 6) break;
      f.setAttr("route_" + n + "_network", r.network());
      f.setAttr("route_" + n + "_ref", r.ref());
      if (r.ref() == null) f.setAttr("route_" + n + "_name", r.name());
    }
  }

  @Override
  public List<VectorTile.Feature> postProcessLayerFeatures(String layer, int zoom, List<VectorTile.Feature> items) {
    return FeatureMerge.mergeLineStrings(items, 0, 0.5, 4);
  }

  @Override public String name() { return "TacNav Sentieri"; }
  @Override public String description() { return "Sentieri con difficoltà e percorsi escursionistici numerati"; }
  @Override public String attribution() { return "© OpenStreetMap contributors"; }
  @Override public String version() { return "1"; }
  @Override public boolean isOverlay() { return true; }

  public static void main(String[] args) throws Exception {
    Arguments a = Arguments.fromArgsOrConfigFile(args);
    Planetiler.create(a).setProfile(new Sentieri())
      .addOsmSource("osm", Path.of(a.getString("osm", "file OSM", "sentieri.osm.pbf")))
      .overwriteOutput(Path.of(a.getString("out", "uscita", "sentieri.pmtiles")))
      .run();
  }
}
