#ifndef GB_LIGHTING_INCLUDED
#define GB_LIGHTING_INCLUDED
// Glitterbug's look: soft toon light, a sky that wraps round a tiny planet, pastel rim light and a candy-coloured fake
// reflection for chrome. "Up" is always away from the planet's centre at the origin.
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

half3 _GB_Sky, _GB_Horizon, _GB_Ground, _GB_Rim, _GB_Haze;
float4 _GB_Fog;          // x: start distance, y: density, z: night amount (0 day .. 1 night), w: glitter glow at night
float4 _GB_Lamp;         // xyz: player head-lamp position, w: strength

half3 GBUp(float3 p) { return normalize(p + 1e-4); }

// Hemisphere light round the planet: sky above, a warm bounce from the pastel ground below.
half3 GBAmbient(float3 p, half3 n)
{
    half u = dot(n, GBUp(p)) * .5 + .5;
    half3 c = u > .5 ? lerp(_GB_Horizon, _GB_Sky, (u - .5) * 2) : lerp(_GB_Ground, _GB_Horizon, u * 2);
    return c;
}
// What chrome and glossy candy reflect: the same sky, a bright band on the horizon, and the sun.
half3 GBReflect(float3 p, half3 r, half3 l, half smooth)
{
    half u = dot(r, GBUp(p));
    half3 c = u > 0 ? lerp(_GB_Horizon * 1.25, _GB_Sky * 1.1, saturate(u * 1.6)) : lerp(_GB_Horizon, _GB_Ground * .8, saturate(-u * 3));
    c += _GB_Horizon * .9 * exp(-abs(u) * 14);                                     // studio-like horizon band
    c += _MainLightColor.rgb * pow(saturate(dot(r, l)), lerp(8, 600, smooth)) * lerp(.3, 3, smooth);
    return c;
}
half3 GBFog(half3 c, float3 p)
{
    float d = distance(p, _WorldSpaceCameraPos);
    float f = 1 - exp(-max(0, d - _GB_Fog.x) * _GB_Fog.y);
    return lerp(c, _GB_Haze, saturate(f));
}

// The whole shading model. sheen: soft rim for fabrics and plants. ao: baked contact shadow. Returns lit colour.
half3 GBShade(float3 ws, float4 cs, half3 n, half3 albedo, half metal, half smooth, half ao, half sheen, half3 emission)
{
    half3 v = GetWorldSpaceNormalizeViewDir(ws);
    float4 sc = TransformWorldToShadowCoord(ws);
    Light ml = GetMainLight(sc);
    half3 l = ml.direction;
    half ndl = dot(n, l);
    // soft toon: a wrapped diffuse pushed towards two tones, with a coloured terminator instead of grey
    half wrap = saturate((ndl + .35) / 1.35);
    half band = smoothstep(.30, .52, wrap);
    half lit = lerp(wrap, band, .55) * lerp(1, ml.shadowAttenuation, .92);
    half3 diffuseCol = albedo * (1 - metal);
    half3 term = lerp(half3(.55, .42, .85), half3(1, 1, 1), lit);                  // shadows lean lilac
    half3 col = diffuseCol * ml.color * lit * term;
    col += diffuseCol * GBAmbient(ws, n) * lerp(.55, 1, ao);

    // highlight: a crisp blob that grows softer on rough surfaces
    half3 h = normalize(l + v);
    half sp = pow(saturate(dot(n, h)), lerp(6, 260, smooth * smooth));
    sp = lerp(sp, smoothstep(.45, .55, sp), .5) * smooth * smooth * lerp(.35, 1.6, metal);
    col += ml.color * sp * ml.shadowAttenuation * lerp(half3(1, 1, 1), albedo, metal);

    // reflections: chrome and gloss pick up the sky
    half fres = pow(1 - saturate(dot(n, v)), 4);
    half3 r = reflect(-v, n);
    half3 refl = GBReflect(ws, r, l, smooth);
    col += refl * lerp(fres * smooth * .35, 1, metal) * lerp(half3(1, 1, 1), albedo, metal) * lerp(.6, 1, ao);

    // pastel rim so shapes read against a dark sky
    half rim = pow(1 - saturate(dot(n, v)), 3) * (.25 + sheen);
    col += _GB_Rim * rim * (.35 + .65 * saturate(dot(n, GBUp(ws)) * .5 + .5));

    // the player's helmet lamp, and every other light (Forward+ cluster loop)
    #if defined(_ADDITIONAL_LIGHTS)
    InputData inputData = (InputData)0; inputData.positionWS = ws; inputData.normalWS = n; inputData.viewDirectionWS = v; inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(cs);
    uint count = GetAdditionalLightsCount();
    #if USE_CLUSTER_LIGHT_LOOP
    UNITY_LOOP for (uint li = 0; li < min(URP_FP_DIRECTIONAL_LIGHTS_COUNT, MAX_VISIBLE_LIGHTS); li++)
    {
        Light al = GetAdditionalLight(li, ws, half4(1, 1, 1, 1));
        half d = saturate((dot(n, al.direction) + .3) / 1.3);
        col += diffuseCol * al.color * al.distanceAttenuation * al.shadowAttenuation * d;
    }
    #endif
    LIGHT_LOOP_BEGIN(count)
        Light al = GetAdditionalLight(lightIndex, ws, half4(1, 1, 1, 1));
        half d = saturate((dot(n, al.direction) + .3) / 1.3);
        half3 ah = normalize(al.direction + v);
        half as = pow(saturate(dot(n, ah)), lerp(8, 160, smooth)) * smooth;
        col += (diffuseCol * d + as * lerp(half3(1, 1, 1), albedo, metal)) * al.color * al.distanceAttenuation * al.shadowAttenuation;
    LIGHT_LOOP_END
    #endif

    col += emission;
    return GBFog(col, ws);
}
#endif
