Shader "Hidden/GB/Film"
{
    // Adds one exposure to the running total. Only used when filming.
    Properties { _MainTex ("", 2D) = "black" {} _K ("", Float) = 1 _Dst ("", Float) = 1 }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always Blend One [_Dst]
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            sampler2D _MainTex;
            float _K;
            struct V { float4 p : SV_POSITION; float2 u : TEXCOORD0; };
            V vert(appdata_img i) { V o; o.p = UnityObjectToClipPos(i.vertex); o.u = i.texcoord; return o; }
            float4 frag(V i) : SV_Target { return float4(tex2D(_MainTex, i.u).rgb * _K, 1); }
            ENDHLSL
        }
    }
}
