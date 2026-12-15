# Resolve the same Java-WebSocket stack as the legacy Gradle build.
mkdir -p build/lib
dependency() {
    group=$1 artifact=$2 version=$3
    jar="$artifact-$version.jar"
    dest="build/lib/$jar"
    if [ ! -s "$dest" ]; then
        base="${GRADLE_USER_HOME:-$HOME/.gradle}/caches/modules-2/files-2.1"
        for file in "$base/$group/$artifact/$version"/*/"$jar"; do
            if [ -f "$file" ]; then cp "$file" "$dest"; return; fi
        done
        path=$(printf '%s' "$group" | tr . /)
        curl -fsSL "https://repo.maven.apache.org/maven2/$path/$artifact/$version/$jar" -o "$dest.tmp"
        mv "$dest.tmp" "$dest"
    fi
}
dependency com.google.code.gson gson 2.11.0
dependency org.xerial sqlite-jdbc 3.46.1.0
dependency org.java-websocket Java-WebSocket 1.5.7
dependency org.slf4j slf4j-api 2.0.16
dependency org.slf4j slf4j-simple 2.0.16
CP='build/classes:build/lib/*'
