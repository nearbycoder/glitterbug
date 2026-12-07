Shader "Hidden/GB/Over"
{
    Properties { _MainTex("t", 2D) = "black" {} }
    SubShader { Pass { Blend One OneMinusSrcAlpha ZTest Always ZWrite Off Cull Off
        HLSLPROGRAM
        #pragma vertex V
        #pragma fragment F
        #include "UnityCG.cginc"
        sampler2D _MainTex; struct Vy { float4 p : SV_POSITION; float2 uv : TEXCOORD0; };
        Vy V(appdata_img v) { Vy o; o.p = UnityObjectToClipPos(v.vertex); o.uv = v.texcoord; return o; }
        half4 F(Vy i) : SV_Target { return tex2D(_MainTex, i.uv); }
        ENDHLSL } }
}
