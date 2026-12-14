#import <CoreGraphics/CoreGraphics.h>
#import <Foundation/Foundation.h>
#include <signal.h>
#include <unistd.h>

// Check only the launched process. No screen recording permission is needed.
int main(int argc, char **argv) {
    if (argc != 2 || atoi(argv[1]) <= 0) return 2;
    pid_t pid = atoi(argv[1]);
    int consecutive = 0;
    for (int i = 0; i < 60; i++) {
        @autoreleasepool {
            if (kill(pid, 0) != 0) {
                fprintf(stderr, "OpenUsage exited before the window was ready\n");
                return 1;
            }
            NSArray *windows = CFBridgingRelease(CGWindowListCopyWindowInfo(
                kCGWindowListOptionOnScreenOnly, kCGNullWindowID));
            BOOL visible = NO;
            for (NSDictionary *window in windows) {
                if ([window[(__bridge NSString *)kCGWindowOwnerPID] intValue] != pid) continue;
                NSDictionary *bounds = window[(__bridge NSString *)kCGWindowBounds];
                if ([bounds[@"Width"] intValue] >= 220 && [bounds[@"Height"] intValue] >= 180) {
                    visible = YES;
                    break;
                }
            }
            consecutive = visible ? consecutive + 1 : 0;
            if (consecutive >= 6) {
                puts("OpenUsage dock visible and process running");
                return 0;
            }
            usleep(500000);
        }
    }
    fprintf(stderr, "No persistent OpenUsage window found\n");
    return 1;
}
