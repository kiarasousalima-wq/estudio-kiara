package br.com.kiara.online;

/** Native rendering of M10/Etapa13's existing 25 illustration movement profiles.
 * The original movements are planar, not articulated animal videos.
 */
final class AnimalMotion {
    static final String[] PROFILE={"stride","soar","nod","flutter","bounce","nod","breathe","sway","coil","hop","stride","breathe","peck","prowl","coil","prowl","bounce","nod","fan","peck","breathe","prowl","breathe","stride","nod"};
    static final int[] DURATION={2500,2730,2960,3190,3420,3650,3880,2500,2730,2960,3190,3420,3650,3880,2500,2730,2960,3190,3420,3650,3880,2500,2730,2960,3190};
    private AnimalMotion(){}
    static String profile(int group){return group>=1&&group<=25?PROFILE[group-1]:"";}
    static int duration(int group){return group>=1&&group<=25?DURATION[group-1]:0;}
    /** Midpoint transform: x, y, rotation, x-scale, y-scale, x-skew (degrees).
     * Units follow integracao.css; the caller interpolates the original identity-midpoint-identity loop.
     */
    static float[] midpoint(int group){
        switch(profile(group)){
            case "stride":return new float[]{0,-3,3,1,1,0};
            case "soar":return new float[]{0,-4,-5,1,1,0};
            case "nod":return new float[]{0,0,5,1,1,0};
            case "flutter":return new float[]{0,0,4,.91f,1,0};
            case "bounce":return new float[]{0,-5,-3,1,1,0};
            case "breathe":return new float[]{0,0,0,1.045f,1.045f,0};
            case "sway":return new float[]{2,0,-4,1,1,0};
            case "coil":return new float[]{0,0,-3,1,1,4};
            case "hop":return new float[]{0,-6,0,.97f,.97f,0};
            case "peck":return new float[]{0,2,6,1,1,0};
            case "prowl":return new float[]{3,0,-2,1,1,0};
            case "fan":return new float[]{0,0,2,1.06f,1,0};
            default:return new float[]{0,0,0,1,1,0};
        }
    }
}
