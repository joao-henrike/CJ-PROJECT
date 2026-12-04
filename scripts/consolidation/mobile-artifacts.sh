# R08: verify actual exported assets and native project, without host SDK or
# publishing ports. Native APK requires a separately provisioned Android image.
mobile_artifacts(){
  local mode="$1" img="${2:-cjbank-mobile-consolidation:local}" d
  case "$mode" in bundles|native-plan) ;; *) die 'modo Mobile invalido' ;; esac
  cached "$img"
  d=$(mktemp -d "$STATE/mobile-$mode-XXXXXXXX")
  # Match the tracked mobile source (including local edits) against the image.
  # No full-repository bind, no .env, no secrets and no output of file contents.
  git ls-files -z -- apps/mobile | docker run --rm -i --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --mount "type=bind,source=$ROOT/apps/mobile,target=/source,readonly" --entrypoint node "$img" -e '
const fs=require("fs"), path=require("path");
const names=fs.readFileSync(0,"utf8").split("\0").filter(Boolean);
let count=0, failed=0;
for(const name of names){
  const rel=name.slice("apps/mobile/".length);
  if(["Dockerfile",".dockerignore"].includes(rel))continue;
  if(!rel||rel.split("/").includes(".."))throw Error("path");
  try{
    const a=path.join("/source",rel), b=path.join("/app",rel);
    if(!fs.lstatSync(a).isFile()||!fs.lstatSync(b).isFile()||!fs.readFileSync(a).equals(fs.readFileSync(b)))throw Error("mismatch");
    count++;
  }catch(e){console.log("REVIEW: image/source mismatch",rel);failed++}
}
if(!count||failed)process.exit(1);
console.log("PASS:",count,"tracked mobile files match current source");'
  git rev-parse HEAD > "$d/head.txt"
  docker image inspect "$img" --format '{{.Id}}' > "$d/image.txt"
  docker run --rm --pull never --network none --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 3g --pids-limit 256 \
    -e HOME=/tmp/cj-home -e CI=1 -e EXPO_OFFLINE=1 -e EXPO_NO_TELEMETRY=1 -e EXPO_NO_DOTENV=1 -e EXPO_PUBLIC_API_URL=https://localhost:8443 \
    --mount "type=bind,source=$d,target=/output" --entrypoint sh "$img" -ec '
mkdir -p "$HOME" /tmp/cj-work
cp -R /app/. /tmp/cj-work/
cd /tmp/cj-work
node --test test/banking-logic.test.cjs
if [ "$1" = bundles ]; then
  ./node_modules/.bin/expo export --platform web --output-dir /output/web
  ./node_modules/.bin/expo export --platform android --output-dir /output/android-bundle
  node -e '"'"'
const fs=require("fs"),p=require("path");
function files(d){return fs.readdirSync(d,{withFileTypes:true}).flatMap(x=>x.isDirectory()?files(p.join(d,x.name)):[p.join(d,x.name)])}
for(const [name,dir] of [["web","/output/web"],["android","/output/android-bundle"]]){
 const all=files(dir), js=all.filter(f=>/\.(js|hbc|bundle)$/.test(f)&&fs.statSync(f).size>0);
 if(!js.length)throw Error("missing bundle: "+name);
 if(name==="web"&&!fs.statSync(p.join(dir,"index.html")).size)throw Error("missing web index");
 console.log("PASS: "+name+" export; "+js.length+" nonempty JS/Hermes bundles, "+all.length+" files");
}'"'"'
else
  ./node_modules/.bin/expo prebuild --platform android --no-install
  test -s android/gradle/wrapper/gradle-wrapper.properties
  test -s android/app/build.gradle
  test -s android/app/src/main/AndroidManifest.xml
  node -e '"'"'
const fs=require("fs"), a="android/app/src/";
const m=fs.readFileSync(a+"main/AndroidManifest.xml","utf8");
const main=fs.readFileSync(a+"main/res/xml/cj_network_security_config.xml","utf8");
const debug=fs.readFileSync(a+"debug/res/xml/cj_network_security_config.xml","utf8");
if(!m.includes("android.permission.NFC")||!m.includes("@xml/cj_network_security_config")||!m.includes("android:usesCleartextTraffic=\"false\"")||!main.includes("cleartextTrafficPermitted=\"false\"")||main.includes("src=\"user\"")||!debug.includes("<debug-overrides>"))throw Error("native contract");
console.log("PASS: generated Android manifest, NFC permission and debug/release TLS policies");'"'"'
  cp -R android /output/android-project
  node -e '"'"'
const fs=require("fs"),pkg=require("./package.json"),rn=require("react-native/package.json"),expo=require("expo/package.json");
const result={expo:expo.version,reactNative:rn.version,package:require("./app.json").expo.android.package,gradleWrapper:fs.readFileSync("android/gradle/wrapper/gradle-wrapper.properties","utf8").split("\n").filter(x=>x.startsWith("distributionUrl="))};
fs.writeFileSync("/output/toolchain.json",JSON.stringify(result,null,2)+"\n");
console.log("PASS: native toolchain inputs recorded; SDK and Gradle build still required");'"'"'
fi
' sh "$mode"
  # Only artifacts from the disposable container; no private runtime config.
  (cd "$d"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
  note "MOBILE_ARTIFACTS=$d"
  note 'LIMIT: export/prebuild nao certifica APK, AAB, renderizacao em dispositivo ou NFC fisico; prebuild offline pode exigir template provisionado'
}
